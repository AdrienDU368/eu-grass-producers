// Actions d'administration (05 §17). Chaque requête vérifie la session ;
// chaque mutation exige le jeton anti-CSRF et, pour un statut, passe par
// public.change_status(..., 'ADMIN') avec une raison (R18). Aucune IA ici.
import { csrfToken, getSession, requireCsrf, type AdminSession } from '../auth.js';
import { hmacSha256Hex } from '../crypto.js';
import type { Db, Row } from '../db.js';
import { DbBusinessError } from '../db.js';
import type { Env } from '../env.js';
import { hasPepper } from '../env.js';
import { dispatchWorkflow } from '../github.js';
import { HttpError, jsonResponse, readBodyObject, redirectResponse } from '../http.js';
import {
  enumArray, EU_COUNTRIES, FEEDBACK_STATES, GRAIN_POLICIES, isHttpUrl, isLanguageCode, isSlug,
  optionalText, parseBool, parsePositiveInt, PRODUCER_STATUSES, ROBOTS, SOURCE_KINDS, SPECIES_CODES,
  trimmedString, WORKFLOW_BY_ROBOT, WORKFLOW_FILES,
} from '../validate.js';

function wantsJson(request: Request): boolean {
  return (request.headers.get('content-type') ?? '').includes('application/json');
}

function mutationOk(request: Request, message: string, extra?: Record<string, unknown>): Response {
  if (wantsJson(request)) return jsonResponse({ ok: true, message, ...(extra ?? {}) });
  return redirectResponse(`/admin?message=${encodeURIComponent(message)}`, [], 303);
}

function businessError(err: unknown): HttpError | null {
  if (err instanceof DbBusinessError) {
    return new HttpError(409, `Action refusée par la base (${err.code}). Vérifiez les preuves et le statut actuel.`);
  }
  return null;
}

function requiredReason(body: Record<string, unknown>, max = 1000): string {
  const reason = trimmedString(body.reason, max);
  if (!reason) throw new HttpError(400, 'Une raison est requise pour chaque décision.');
  return reason;
}

function optionalHttp(body: Record<string, unknown>, field: string): string | null {
  const raw = body[field];
  if (raw === undefined || raw === null || raw === '') return null;
  const text = optionalText(raw, 2048);
  if (text === null || !isHttpUrl(text)) throw new HttpError(400, `Lien invalide : ${field}.`);
  return text;
}

async function bodyAndCsrf(
  request: Request,
  env: Env,
  session: AdminSession,
  maxBytes = 32768,
): Promise<Record<string, unknown>> {
  const body = await readBodyObject(request, maxBytes);
  await requireCsrf(request, env, session, body);
  return body;
}

// ---------------------------------------------------------------------------
// Lectures partagées page + API JSON
// ---------------------------------------------------------------------------

export async function getCountsByStatus(db: Db): Promise<Row[]> {
  return db.query(
    `select status::text as status, count(*)::int as n from public.producers group by status order by status`,
  );
}

export interface ReviewCase extends Row {
  evidence: Row[];
  readings: Row[];
  texts: Row[];
}

export async function getReviewCases(db: Db, limit = 50): Promise<ReviewCase[]> {
  const producers = await db.query<Row>(
    `select id, slug, farm_name, commune, country_code, status::text as status, review_required,
            review_reason, status_reason, species, validation_mode::text as validation_mode,
            finishing_protocol, website_url, priority_score
       from public.producers
      where review_required = true or status = 'CANDIDATE'
      order by priority_score desc, created_at asc
      limit $1`,
    [limit],
  );
  if (producers.length === 0) return [];
  const ids = producers.map((p) => p.id);
  const evidence = await db.query<Row>(
    `select producer_id, kind::text as kind, species_code::text as species_code, supports, source_url,
            quote, quote_language, verified_verbatim, last_confirmed_at, label_id
       from public.evidence where producer_id = any($1::bigint[]) order by last_confirmed_at desc`,
    [ids],
  );
  const readings = await db.query<Row>(
    `select producer_id, provider, model, conclusion::text as conclusion, payload, created_at
       from public.ai_readings where producer_id = any($1::bigint[]) order by created_at desc limit 200`,
    [ids],
  );
  const texts = await db.query<Row>(
    `select producer_id, source_url, left(body, 3000) as body_excerpt, collected_at
       from public.evidence_texts where producer_id = any($1::bigint[]) order by collected_at desc limit 100`,
    [ids],
  );
  const byProducer = (rows: Row[]): Map<string, Row[]> => {
    const map = new Map<string, Row[]>();
    for (const row of rows) {
      const key = String(row.producer_id);
      if (!map.has(key)) map.set(key, []);
      map.get(key)?.push(row);
    }
    return map;
  };
  const evMap = byProducer(evidence);
  const readMap = byProducer(readings);
  const textMap = byProducer(texts);
  return producers.map((p) => ({
    ...p,
    evidence: evMap.get(String(p.id)) ?? [],
    readings: readMap.get(String(p.id)) ?? [],
    texts: textMap.get(String(p.id)) ?? [],
  }));
}

export async function getFeedbackList(db: Db, state?: string): Promise<Row[]> {
  return db.query(
    `select id, producer_id, kind, left(message, 600) as message, proof_url, honor_statement,
            language, state, due_at, created_at, handled_at
       from public.user_feedback
      where ($1::text is null or state = $1)
      order by (kind = 'PROFILE_DELETION') desc, due_at asc nulls last, created_at desc
      limit 100`,
    [state ?? null],
  );
}

export async function getLabels(db: Db): Promise<Row[]> {
  return db.query(
    `select id, name, country_code, official_url, spec_url, left(spec_summary, 600) as spec_summary,
            grain_policy::text as grain_policy, left(proof_excerpt, 600) as proof_excerpt,
            approved_by_admin_at, last_checked_at
       from public.labels order by name limit 200`,
  );
}

export async function getSources(db: Db): Promise<Row[]> {
  return db.query(
    `select id, kind, name, url, country_code, language, feed_url, sitemap_url, label_id,
            enabled, last_read_at, producers_found_count
       from public.sources order by enabled desc, name limit 200`,
  );
}

export async function getRobots(db: Db): Promise<Row[]> {
  return db.query(
    `select robot, paused, pause_reason, locked_until, last_run_at, last_success_at
       from public.worker_state order by robot`,
  );
}

export interface QuotaRow extends Row {
  pct: number | null;
}

export async function getQuotas(db: Db): Promise<QuotaRow[]> {
  const rows = await db.query<Row>(
    `select l.service, l.metric, l.period, l.free_limit, l.internal_cap,
            a.used, a.period_start, a.blocked_until,
            case when l.internal_cap > 0 and a.used is not null
                 then round(100.0 * a.used / l.internal_cap, 1) end as pct
       from public.quota_limits l
       left join public.api_quotas a
         on a.service = l.service and a.metric = l.metric and a.period = l.period
        and a.period_start = case l.period
              when 'DAY' then (now() at time zone 'UTC')::date
              else date_trunc('month', now() at time zone 'UTC')::date end
      order by l.service, l.metric, l.period`,
  );
  return rows as QuotaRow[];
}

export async function getSettings(db: Db): Promise<Row[]> {
  return db.query('select key, value, updated_at from public.app_settings order by key');
}

export async function getMapProducers(db: Db, limit = 500): Promise<Row[]> {
  return db.query(
    `select id, slug, farm_name, commune, country_code, status::text as status, review_required,
            extensions.st_x(location::extensions.geometry) as lng,
            extensions.st_y(location::extensions.geometry) as lat,
            location_source
       from public.producers order by status, farm_name limit $1`,
    [limit],
  );
}

export async function getAudit(db: Db, producerId: number | string): Promise<Row[]> {
  return db.query(
    `select id, created_at, action, old_status::text as old_status, new_status::text as new_status,
            reason, source, actor, changed_fields
       from public.audit_logs where producer_id = $1 order by created_at desc limit 100`,
    [producerId],
  );
}

export async function getRegions(db: Db): Promise<Row[]> {
  return db.query('select nuts2_code, country_code, name from public.regions order by country_code, name limit 300');
}

// ---------------------------------------------------------------------------
// Routeur /admin/api/*  (rest = segments après /admin/api)
// ---------------------------------------------------------------------------

export async function handleAdminApi(request: Request, env: Env, db: Db, rest: string[]): Promise<Response> {
  const session = await getSession(request, env);
  if (!session) throw new HttpError(401, 'Connexion administrateur requise.');
  const method = request.method.toUpperCase();
  const [head, second, third] = rest;

  // --- Lectures JSON ---
  if (method === 'GET') {
    if (head === 'review') return jsonResponse({ ok: true, cases: await getReviewCases(db) });
    if (head === 'feedback') {
      const state = new URL(request.url).searchParams.get('state') ?? undefined;
      if (state !== undefined && !(FEEDBACK_STATES as readonly string[]).includes(state)) {
        throw new HttpError(400, 'État invalide.');
      }
      return jsonResponse({ ok: true, feedback: await getFeedbackList(db, state) });
    }
    if (head === 'labels') return jsonResponse({ ok: true, labels: await getLabels(db) });
    if (head === 'sources') return jsonResponse({ ok: true, sources: await getSources(db) });
    if (head === 'robots') return jsonResponse({ ok: true, robots: await getRobots(db) });
    if (head === 'quotas') return jsonResponse({ ok: true, quotas: await getQuotas(db) });
    if (head === 'settings') return jsonResponse({ ok: true, settings: await getSettings(db) });
    if (head === 'map') return jsonResponse({ ok: true, producers: await getMapProducers(db, 1000) });
    if (head === 'producers' && parsePositiveInt(second) !== null && (third === 'audit' || third === 'journal')) {
      return jsonResponse({ ok: true, audit: await getAudit(db, second as string) });
    }
    if (head === 'producers') {
      const status = new URL(request.url).searchParams.get('status');
      if (status !== null && !(PRODUCER_STATUSES as readonly string[]).includes(status)) {
        throw new HttpError(400, 'Statut invalide.');
      }
      const rows = await db.query(
        `select id, slug, farm_name, commune, country_code, status::text as status, review_required,
                extensions.st_x(location::extensions.geometry) as lng,
                extensions.st_y(location::extensions.geometry) as lat
           from public.producers where ($1::text is null or status::text = $1) order by farm_name limit 500`,
        [status],
      );
      return jsonResponse({ ok: true, producers: rows });
    }
    throw new HttpError(404, 'Route administrative introuvable.');
  }

  if (method !== 'POST') throw new HttpError(405, 'Méthode non autorisée.');

  try {
    // --- Décision de statut ---
    if (head === 'producers' && parsePositiveInt(second) !== null && third === 'status') {
      const body = await bodyAndCsrf(request, env, session);
      const producerId = second as string;
      if (!(PRODUCER_STATUSES as readonly string[]).includes(String(body.status))) {
        throw new HttpError(400, 'Statut cible invalide.');
      }
      const reason = requiredReason(body);
      if (parseBool(body.clear_review)) {
        await db.withActor('ADMIN', [
          {
            text: 'update public.producers set review_required = false, review_reason = null where id = $1',
            params: [producerId],
          },
        ]);
      }
      await db.query('select public.change_status($1::bigint, $2::public.producer_status, $3, $4, $5)', [
        producerId, body.status, reason, 'admin', 'ADMIN',
      ]);
      return mutationOk(request, 'Statut mis à jour.');
    }

    // --- Déplacement d'un marqueur (carte admin) ---
    if (head === 'producers' && parsePositiveInt(second) !== null && third === 'location') {
      const body = await bodyAndCsrf(request, env, session);
      const lat = Number(body.lat);
      const lng = Number(body.lng);
      if (!Number.isFinite(lat) || !Number.isFinite(lng) || lat < -90 || lat > 90 || lng < -180 || lng > 180) {
        throw new HttpError(400, 'Coordonnées invalides.');
      }
      await db.withActor('ADMIN', [
        {
          text: `update public.producers
                    set location = extensions.st_setsrid(extensions.st_makepoint($2, $3), 4326)::extensions.geography,
                        location_source = 'ADMIN'
                  where id = $1`,
          params: [second, lng, lat],
        },
      ]);
      return mutationOk(request, 'Position enregistrée.');
    }

    // --- Suppression définitive d'un profil ---
    if (head === 'producers' && parsePositiveInt(second) !== null && third === 'erase') {
      const body = await bodyAndCsrf(request, env, session);
      if (!parseBool(body.confirm)) throw new HttpError(400, 'Confirmation requise avant suppression définitive.');
      requiredReason(body);
      const producer = await db.queryOne<{ public_email: string | null; website_domain: string | null; website_url: string | null }>(
        'select public_email, website_domain, website_url from public.producers where id = $1',
        [second],
      );
      if (!producer) throw new HttpError(404, 'Ferme introuvable.');
      let emailHash: string | null = null;
      let domainHash: string | null = null;
      // Domaine : colonne dédiée, sinon nom d'hôte de l'adresse du site.
      let domain: string | null = producer.website_domain?.trim().toLowerCase() || null;
      if (!domain && producer.website_url) {
        try {
          domain = new URL(producer.website_url).hostname.toLowerCase() || null;
        } catch {
          domain = null;
        }
      }
      if (producer.public_email || domain) {
        if (!hasPepper(env)) throw new HttpError(500, 'Service temporairement indisponible.');
        if (producer.public_email) {
          emailHash = await hmacSha256Hex(env.HASH_PEPPER as string, producer.public_email.trim().toLowerCase());
        }
        if (domain) {
          domainHash = await hmacSha256Hex(env.HASH_PEPPER as string, domain);
        }
      }
      await db.query('select public.erase_producer($1::bigint, $2, $3)', [second, emailHash, domainHash]);
      return mutationOk(request, 'Profil effacé (empreintes d’opposition conservées).');
    }

    // --- Signalements / ré-évaluations ---
    if (head === 'feedback' && parsePositiveInt(second) !== null && third === 'handle') {
      const body = await bodyAndCsrf(request, env, session);
      const newState = String(body.state ?? '');
      if (!['IN_REVIEW', 'ACCEPTED', 'REFUSED', 'SPAM', 'DUPLICATE'].includes(newState)) {
        throw new HttpError(400, 'État invalide.');
      }
      const feedback = await db.queryOne<{ kind: string; producer_id: string | number | null }>(
        'select kind, producer_id from public.user_feedback where id = $1',
        [second],
      );
      if (!feedback) throw new HttpError(404, 'Signalement introuvable.');
      await db.query(
        `update public.user_feedback
            set state = $2, handled_at = case when $2 = 'IN_REVIEW' then null else now() end
          where id = $1`,
        [second, newState],
      );
      // Ré-évaluation acceptée : REJECTED -> CANDIDATE via change_status ADMIN (02 §9).
      if (newState === 'ACCEPTED' && feedback.kind === 'REEVALUATION' && feedback.producer_id !== null) {
        const producer = await db.queryOne<{ status: string }>(
          'select status::text as status from public.producers where id = $1',
          [feedback.producer_id],
        );
        if (producer?.status === 'REJECTED') {
          const reason = trimmedString(body.reason, 1000) ?? 'Ré-évaluation acceptée : nouvelle étude.';
          await db.query('select public.change_status($1::bigint, $2::public.producer_status, $3, $4, $5)', [
            feedback.producer_id, 'CANDIDATE', reason, 'feedback_reevaluation', 'ADMIN',
          ]);
        }
      }
      return mutationOk(request, 'Signalement traité.');
    }

    // --- Labels ---
    if (head === 'labels' && !second) {
      const body = await bodyAndCsrf(request, env, session);
      const name = trimmedString(body.name, 200);
      if (!name) throw new HttpError(400, 'Nom du label requis.');
      const grainPolicy = body.grain_policy === undefined ? 'UNKNOWN' : String(body.grain_policy);
      if (!(GRAIN_POLICIES as readonly string[]).includes(grainPolicy)) throw new HttpError(400, 'Règle céréales invalide.');
      const specUrl = optionalHttp(body, 'spec_url');
      const proofExcerpt = optionalText(body.proof_excerpt, 4000);
      if (grainPolicy === 'STRICTLY_FORBIDDEN' && (!specUrl || !proofExcerpt)) {
        throw new HttpError(400, 'Un label strictement interdit exige l’adresse du cahier des charges et un extrait de preuve.');
      }
      const labelCountry = optionalText(body.country_code, 2);
      if (labelCountry !== null && !(EU_COUNTRIES as readonly string[]).includes(labelCountry)) {
        throw new HttpError(400, 'Pays invalide.');
      }
      await db.query(
        `insert into public.labels (name, country_code, official_url, spec_url, spec_summary, grain_policy, proof_excerpt)
         values ($1, $2, $3, $4, $5, $6::public.grain_policy, $7)`,
        [
          name,
          labelCountry,
          optionalHttp(body, 'official_url'), specUrl,
          optionalText(body.spec_summary, 4000), grainPolicy, proofExcerpt,
        ],
      );
      return mutationOk(request, 'Label ajouté.');
    }
    if (head === 'labels' && parsePositiveInt(second) !== null && third === 'update') {
      const body = await bodyAndCsrf(request, env, session);
      const current = await db.queryOne<Row>('select * from public.labels where id = $1', [second]);
      if (!current) throw new HttpError(404, 'Label introuvable.');
      const grainPolicy = body.grain_policy === undefined ? String(current.grain_policy) : String(body.grain_policy);
      if (!(GRAIN_POLICIES as readonly string[]).includes(grainPolicy)) throw new HttpError(400, 'Règle céréales invalide.');
      const specUrl = body.spec_url === undefined ? (current.spec_url as string | null) : optionalHttp(body, 'spec_url');
      const proofExcerpt = body.proof_excerpt === undefined
        ? (current.proof_excerpt as string | null)
        : optionalText(body.proof_excerpt, 4000);
      if (grainPolicy === 'STRICTLY_FORBIDDEN' && (!specUrl || !proofExcerpt)) {
        throw new HttpError(400, 'Un label strictement interdit exige l’adresse du cahier des charges et un extrait de preuve.');
      }
      const finalCountry = body.country_code === undefined || body.country_code === ''
        ? (body.country_code === '' ? null : (current.country_code as string | null))
        : optionalText(body.country_code, 2);
      if (finalCountry !== null && !(EU_COUNTRIES as readonly string[]).includes(finalCountry)) {
        throw new HttpError(400, 'Pays invalide.');
      }
      await db.query(
        `update public.labels
            set grain_policy = $2::public.grain_policy, spec_url = $3,
                proof_excerpt = $4, spec_summary = $5, official_url = $6,
                country_code = $7
          where id = $1`,
        [
          second, grainPolicy, specUrl, proofExcerpt,
          body.spec_summary === undefined ? current.spec_summary : optionalText(body.spec_summary, 4000),
          body.official_url === undefined ? current.official_url : optionalHttp(body, 'official_url'),
          finalCountry,
        ],
      );
      return mutationOk(request, 'Label mis à jour.');
    }
    if (head === 'labels' && parsePositiveInt(second) !== null && third === 'approve') {
      const body = await bodyAndCsrf(request, env, session);
      void body;
      const updated = await db.query<{ id: string }>(
        'update public.labels set approved_by_admin_at = now() where id = $1 returning id',
        [second],
      );
      if (updated.length === 0) throw new HttpError(404, 'Label introuvable.');
      return mutationOk(request, 'Label approuvé.');
    }

    // --- Sources ---
    if (head === 'sources' && !second) {
      const body = await bodyAndCsrf(request, env, session);
      if (!isSlugOrSourceKind(body.kind)) throw new HttpError(400, 'Type de source invalide.');
      const name = trimmedString(body.name, 200);
      const url = optionalHttp(body, 'url');
      if (!name || !url) throw new HttpError(400, 'Nom et adresse de la source sont requis.');
      const country = optionalText(body.country_code, 2);
      if (country !== null && !(EU_COUNTRIES as readonly string[]).includes(country)) {
        throw new HttpError(400, 'Pays invalide.');
      }
      const language = optionalText(body.language, 10);
      if (language !== null && !isLanguageCode(language)) throw new HttpError(400, 'Langue invalide.');
      const labelId = body.label_id === undefined || body.label_id === '' ? null : parsePositiveInt(body.label_id);
      if (body.label_id !== undefined && body.label_id !== '' && labelId === null) {
        throw new HttpError(400, 'Label invalide.');
      }
      await db.query(
        `insert into public.sources (kind, name, url, country_code, language, feed_url, sitemap_url, label_id, enabled)
         values ($1, $2, $3, $4, $5, $6, $7, $8, $9)`,
        [
          body.kind, name, url, country, language,
          optionalHttp(body, 'feed_url'), optionalHttp(body, 'sitemap_url'),
          labelId, parseBool(body.enabled),
        ],
      );
      return mutationOk(request, 'Source ajoutée (désactivée tant qu’elle n’est pas approuvée).');
    }
    if (head === 'sources' && parsePositiveInt(second) !== null && (third === 'enable' || third === 'approve' || third === 'disable')) {
      await bodyAndCsrf(request, env, session);
      const updated = await db.query<{ id: string }>(
        'update public.sources set enabled = $2 where id = $1 returning id',
        [second, third !== 'disable'],
      );
      if (updated.length === 0) throw new HttpError(404, 'Source introuvable.');
      return mutationOk(request, third === 'disable' ? 'Source désactivée.' : 'Source activée.');
    }

    // --- Repérage ---
    if (head === 'exploration' && !second) {
      const body = await bodyAndCsrf(request, env, session);
      const nuts2 = optionalText(body.nuts2_code, 4);
      if (nuts2) {
        if (!/^[A-Z]{2}[A-Z0-9]{2}$/.test(nuts2)) throw new HttpError(400, 'Code de région invalide.');
        const language = optionalText(body.language, 10);
        if (!language || !isLanguageCode(language)) throw new HttpError(400, 'Langue de recherche requise.');
        if (!(SPECIES_CODES as readonly string[]).includes(String(body.species_code))) {
          throw new HttpError(400, 'Espèce requise.');
        }
        const region = await db.queryOne<{ nuts2_code: string }>(
          'select nuts2_code from public.regions where nuts2_code = $1',
          [nuts2],
        );
        if (!region) throw new HttpError(400, 'Région inconnue.');
        await db.query(
          `insert into public.exploration_queue (nuts2_code, language, species_code)
           values ($1, $2, $3::public.species_code) on conflict (nuts2_code, language, species_code) do nothing`,
          [nuts2, language, body.species_code],
        );
        return mutationOk(request, 'Ligne ajoutée à la file d’exploration (aucune publication).');
      }
      const text = trimmedString(body.text, 2000);
      if (!text) throw new HttpError(400, 'Nom ou adresse à explorer requis.');
      const languageRaw = body.language;
      const language = languageRaw !== undefined && languageRaw !== '' && isLanguageCode(languageRaw) ? languageRaw : null;
      await db.query(
        `insert into public.user_feedback (kind, message, language, state)
         values ('NEW_PRODUCER', $1, $2, 'NEW')`,
        [`Repérage administrateur à explorer : ${text}`, language],
      );
      return mutationOk(request, 'Repérage noté dans la file des administrateurs (aucune publication).');
    }

    // --- Robots : pause / reprise / lancement ---
    if (head === 'robots' && (ROBOTS as readonly string[]).includes(second ?? '') && third === 'pause') {
      const body = await bodyAndCsrf(request, env, session);
      const reason = requiredReason(body, 500);
      await db.query(
        'update public.worker_state set paused = true, pause_reason = $2 where robot = $1',
        [second, reason],
      );
      return mutationOk(request, 'Robot mis en pause.');
    }
    if (head === 'robots' && (ROBOTS as readonly string[]).includes(second ?? '') && third === 'resume') {
      await bodyAndCsrf(request, env, session);
      await db.query(
        'update public.worker_state set paused = false, pause_reason = null where robot = $1',
        [second],
      );
      return mutationOk(request, 'Robot repris.');
    }
    if (head === 'robots' && (ROBOTS as readonly string[]).includes(second ?? '') && third === 'run') {
      const body = await bodyAndCsrf(request, env, session);
      const workflow = String(body.workflow ?? WORKFLOW_BY_ROBOT[second as string]);
      if (!(WORKFLOW_FILES as string[]).includes(workflow)) throw new HttpError(400, 'Workflow invalide.');
      const dispatched = await dispatchWorkflow(env, workflow);
      return mutationOk(request, dispatched ? 'Lancement demandé.' : 'Demande enregistrée, déclenchement non configuré.', { dispatched });
    }

    // --- Quotas : remise à zéro de blocked_until uniquement (jamais relever un plafond, R12) ---
    // Limite connue : la migration 0001_init.sql §5.15 ne donne à egp_worker que SELECT
    // sur api_quotas ; cet UPDATE exigera un grant futur (migration relue), sinon la base refuse.
    if (head === 'quotas' && second === 'reset') {
      const body = await bodyAndCsrf(request, env, session);
      const service = trimmedString(body.service, 100);
      const metric = trimmedString(body.metric, 100);
      const period = String(body.period ?? '');
      if (!service || !metric || !['DAY', 'MONTH'].includes(period)) {
        throw new HttpError(400, 'Quota invalide.');
      }
      const periodStart = optionalText(body.period_start, 10);
      if (periodStart !== null && !/^\d{4}-\d{2}-\d{2}$/.test(periodStart)) {
        throw new HttpError(400, 'Date de période invalide.');
      }
      const updated = await db.query<{ service: string }>(
        `update public.api_quotas set blocked_until = null
          where service = $1 and metric = $2 and period = $3
            and ($4::date is null or period_start = $4::date)
          returning service`,
        [service, metric, period, periodStart],
      );
      if (updated.length === 0) throw new HttpError(404, 'Compteur introuvable.');
      return mutationOk(request, 'Blocage du compteur levé (les plafonds restent inchangés).');
    }

    // --- Interrupteurs (confirmation explicite exigée) ---
    if (head === 'settings' && !second) {
      const body = await bodyAndCsrf(request, env, session);
      const key = String(body.key ?? '');
      if (!['auto_publish_enabled', 'email_sending_enabled'].includes(key)) {
        throw new HttpError(400, 'Interrupteur inconnu.');
      }
      if (!parseBool(body.confirm)) throw new HttpError(400, 'Confirmation explicite requise.');
      if (body.value === undefined) throw new HttpError(400, 'Valeur requise.');
      if (
        typeof body.value !== 'boolean'
        && !['true', 'false', 'on', 'off', '1', '0'].includes(String(body.value))
      ) {
        throw new HttpError(400, 'Valeur invalide : true ou false.');
      }
      const value = parseBool(body.value);
      const updated = await db.query<{ key: string }>(
        'update public.app_settings set value = $2::jsonb, updated_at = now() where key = $1 returning key',
        [key, JSON.stringify(value)],
      );
      if (updated.length === 0) throw new HttpError(404, 'Interrupteur introuvable.');
      return mutationOk(request, `Interrupteur ${key} réglé à ${value ? 'true' : 'false'}.`);
    }

    // --- Publication du site ---
    if (head === 'publish' && !second) {
      const body = await bodyAndCsrf(request, env, session);
      const workflow = String(body.workflow ?? '06_publish.yml');
      if (workflow !== '06_publish.yml') throw new HttpError(400, 'Seule la publication du site est déclenchée ici.');
      const dispatched = await dispatchWorkflow(env, workflow);
      return mutationOk(request, dispatched ? 'Publication demandée.' : 'Demande enregistrée, déclenchement non configuré.', { dispatched });
    }

    throw new HttpError(404, 'Route administrative introuvable.');
  } catch (err) {
    const mapped = businessError(err);
    if (mapped) throw mapped;
    throw err;
  }
}

function isSlugOrSourceKind(value: unknown): boolean {
  return typeof value === 'string' && (SOURCE_KINDS as readonly string[]).includes(value);
}

export { csrfToken };
