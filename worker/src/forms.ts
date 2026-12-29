// Formulaires publics : feedback unique (05 §13.1/§13.2) et journal de recherche sans résultat (§7).
// Réponse toujours neutre ; rien n'est jamais publié comme un fait (R15).
import { sha256Hex } from './crypto.js';
import type { Db } from './db.js';
import type { Env } from './env.js';
import { hasPepper } from './env.js';
import { HttpError, jsonResponse, readBodyObject } from './http.js';
import { MemoryRateLimiter, visitorHash } from './ratelimit.js';
import { honeypotTriggered, turnstileToken, verifyTurnstile } from './turnstile.js';
import {
  containsEmailOrPhone, FEEDBACK_KINDS, isHttpUrl, isLanguageCode, isSlug, isValidEmail,
  optionalText, parseBool,
} from './validate.js';

export const FEEDBACK_NEUTRAL_MESSAGE = 'Merci. Nous vérifions avant toute modification.';

/** Filet mémoire pour /api/search-log (aucun identifiant n'est stocké durablement). */
export const searchLogLimiter = new MemoryRateLimiter(60, 60 * 60 * 1000);

export interface FeedbackValue {
  kind: string;
  message: string;
  proofUrl: string | null;
  honorStatement: boolean;
  contactEmail: string | null;
  language: string | null;
  producerSlug: string | null;
}

/** Validation pure du formulaire unique (testable sans base ni réseau). */
export function validateFeedback(body: Record<string, unknown>): { value: FeedbackValue; errors: string[] } {
  const errors: string[] = [];
  const kindRaw = body.kind;
  const kind = typeof kindRaw === 'string' && (FEEDBACK_KINDS as readonly string[]).includes(kindRaw) ? kindRaw : null;
  if (!kind) errors.push('Choix invalide.');

  const messageRaw = body.message ?? body.comment ?? body.text;
  const message = typeof messageRaw === 'string' ? messageRaw.trim() : '';
  if (message.length === 0 || message.length > 4000) errors.push('Message invalide (4000 caractères au plus).');

  const proofRaw = body.proof_url ?? body.proofUrl;
  if (proofRaw !== undefined && proofRaw !== null && proofRaw !== '' && typeof proofRaw !== 'string') {
    errors.push('Lien invalide : adresses http et https seulement.');
  }
  const proofUrl = optionalText(proofRaw, 2048);
  if (proofRaw !== undefined && proofRaw !== null && proofRaw !== '' && proofUrl !== null && !isHttpUrl(proofUrl)) {
    errors.push('Lien invalide : adresses http et https seulement.');
  }
  if (typeof proofRaw === 'string' && proofRaw.trim().length > 2048) errors.push('Lien trop long.');

  const honorStatement = parseBool(body.honor_statement ?? body.honorStatement);
  if (kind === 'REEVALUATION' && !honorStatement) {
    errors.push('Attestation sur l’honneur requise pour une ré-évaluation.');
  }

  let contactEmail: string | null = null;
  const emailRaw = body.contact_email ?? body.contactEmail;
  if (emailRaw !== undefined && emailRaw !== null && emailRaw !== '') {
    if (isValidEmail(emailRaw)) contactEmail = String(emailRaw).trim().toLowerCase();
    else errors.push('Adresse e-mail invalide.');
  }

  let language: string | null = null;
  const langRaw = body.language ?? body.lang;
  if (langRaw !== undefined && langRaw !== null && langRaw !== '') {
    if (isLanguageCode(langRaw)) language = langRaw;
    else errors.push('Langue invalide.');
  }

  const slugRaw = body.producer_slug ?? body.slug;
  const producerSlug = isSlug(slugRaw) ? slugRaw : null;

  return {
    value: {
      kind: kind ?? '',
      message,
      proofUrl: proofUrl !== null && isHttpUrl(proofUrl) ? proofUrl : null,
      honorStatement,
      contactEmail,
      language,
      producerSlug,
    },
    errors,
  };
}

function neutral(): Response {
  return jsonResponse({ ok: true, message: FEEDBACK_NEUTRAL_MESSAGE });
}

export async function handleFeedback(request: Request, env: Env, db: Db): Promise<Response> {
  const body = await readBodyObject(request, 32768);

  // Champ piège : réponse neutre, aucune écriture, aucune distinction visible.
  if (honeypotTriggered(body)) return neutral();

  if (!(await verifyTurnstile(env, turnstileToken(body)))) {
    throw new HttpError(403, 'Vérification anti-robot refusée.');
  }
  if (!hasPepper(env)) throw new HttpError(500, 'Service temporairement indisponible.');

  const { value, errors } = validateFeedback(body);
  if (errors.length > 0) throw new HttpError(400, errors.join(' '));

  const senderHash = await visitorHash(request, env.HASH_PEPPER as string);

  // Limite durable : 5 envois / heure / visiteur, comptés par l'empreinte quotidienne.
  const counted = await db.queryOne<{ n: number }>(
    `select count(*)::int as n from public.user_feedback
      where sender_hash = $1 and created_at > now() - interval '1 hour'`,
    [senderHash],
  );
  if ((counted?.n ?? 0) >= 5) throw new HttpError(429, 'Trop d’envois. Merci de réessayer plus tard.');

  // Producteur visé éventuel : simple rattachement interne, jamais publié (R15, R19).
  let producerId: number | string | null = null;
  if (value.producerSlug) {
    const producer = await db.queryOne<{ id: number | string }>(
      'select id from public.producers where slug = $1',
      [value.producerSlug],
    );
    producerId = producer?.id ?? null;
  }

  const contentHash = await sha256Hex(
    [value.kind, String(producerId ?? ''), value.message, value.proofUrl ?? ''].join('|'),
  );
  const duplicate = await db.queryOne<{ id: string }>(
    `select id from public.user_feedback
      where content_hash = $1 and created_at > now() - interval '30 days' limit 1`,
    [contentHash],
  );
  if (duplicate) return neutral();

  await db.query(
    `insert into public.user_feedback
       (producer_id, kind, message, proof_url, honor_statement, contact_email, language, sender_hash, content_hash, state, due_at)
     values ($1, $2, $3, $4, $5, $6, $7, $8, $9, 'NEW',
             case when $2 = 'PROFILE_DELETION' then now() + interval '30 days' else null end)`,
    [
      producerId, value.kind, value.message, value.proofUrl, value.honorStatement,
      value.contactEmail, value.language, senderHash, contentHash,
    ],
  );
  return neutral();
}

export interface SearchLogValue {
  query: string | null;
  filters: Record<string, unknown>;
  language: string | null;
}

/** Validation pure : aucun e-mail, aucun téléphone, aucune position. */
export function validateSearchLog(body: Record<string, unknown>): { value: SearchLogValue; omit: boolean; errors: string[] } {
  const errors: string[] = [];
  const queryRaw = body.query ?? body.q;
  let query: string | null = null;
  let omit = false;
  if (queryRaw !== undefined && queryRaw !== null && queryRaw !== '') {
    if (typeof queryRaw !== 'string' || queryRaw.length > 200) {
      errors.push('Recherche trop longue.');
    } else if (containsEmailOrPhone(queryRaw)) {
      omit = true; // ni refus bruyant ni stockage : le texte n'est simplement pas enregistré
    } else {
      query = queryRaw.trim() || null;
    }
  }

  let filters: Record<string, unknown> = {};
  const filtersRaw = (body.filters ?? {}) as unknown;
  if (filtersRaw === null || typeof filtersRaw !== 'object' || Array.isArray(filtersRaw)) {
    errors.push('Filtres invalides.');
  } else {
    const serialized = JSON.stringify(filtersRaw);
    if (serialized.length > 4000) errors.push('Filtres trop volumineux.');
    else filters = sanitizeFilters(filtersRaw as Record<string, unknown>, 0);
  }

  let language: string | null = null;
  const langRaw = body.language ?? body.lang;
  if (langRaw !== undefined && langRaw !== null && langRaw !== '') {
    if (isLanguageCode(langRaw)) language = langRaw;
    else errors.push('Langue invalide.');
  }
  return { value: { query, filters, language }, omit, errors };
}

function sanitizeFilters(input: Record<string, unknown>, depth: number): Record<string, unknown> {
  const out: Record<string, unknown> = {};
  if (depth > 3) return out;
  for (const [key, value] of Object.entries(input).slice(0, 50)) {
    if (key.length > 60) continue;
    if (value === null || typeof value === 'string' || typeof value === 'boolean') {
      out[key] = typeof value === 'string' ? value.slice(0, 200) : value;
    } else if (typeof value === 'number' && Number.isFinite(value)) {
      out[key] = value;
    } else if (Array.isArray(value)) {
      out[key] = value.slice(0, 20).map((v) => (typeof v === 'string' ? v.slice(0, 200) : Number.isFinite(v) ? v : null)).filter((v) => v !== null);
    } else if (typeof value === 'object') {
      out[key] = sanitizeFilters(value as Record<string, unknown>, depth + 1);
    }
  }
  return out;
}

export async function handleSearchLog(request: Request, env: Env, db: Db): Promise<Response> {
  const body = await readBodyObject(request, 8192);
  const { value, omit, errors } = validateSearchLog(body);
  if (errors.length > 0) throw new HttpError(400, errors.join(' '));
  if (omit) return jsonResponse({ ok: true });

  if (hasPepper(env)) {
    const key = await visitorHash(request, env.HASH_PEPPER as string);
    if (!searchLogLimiter.tryAcquire(key)) throw new HttpError(429, 'Trop de recherches.');
  }
  await db.query('insert into public.search_logs (query, filters, language) values ($1, $2::jsonb, $3)', [
    value.query,
    JSON.stringify(value.filters),
    value.language,
  ]);
  return jsonResponse({ ok: true });
}
