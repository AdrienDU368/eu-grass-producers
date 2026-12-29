// Lien unique de l'éleveur (04 §8.5) :
// - demande : slug seulement, réponse toujours identique, aucune donnée dans le déclenchement ;
// - envoi : jeton lu après « # » côté client, posté ici ; usage unique, 24 h (posé par le robot) ;
// - modifications directes limitées ; alimentation, finition, e-mail/téléphone => vérification (feedback).
import { hmacSha256Hex, sha256Hex } from './crypto.js';
import type { Db } from './db.js';
import type { Env } from './env.js';
import { hasPepper } from './env.js';
import { dispatchRepositoryEvent } from './github.js';
import { HttpError, jsonResponse, readBodyObject } from './http.js';
import { honeypotTriggered, turnstileToken, verifyTurnstile } from './turnstile.js';
import {
  enumArray, FARM_STAY_TYPES, isDateOnly, isHttpUrl, isSlug, isValidEmail, optionalText,
  parsePositiveInt, PRODUCT_CODES, TRI_STATE,
} from './validate.js';

export const MAGIC_REQUEST_MESSAGE = 'Si une adresse est enregistrée, un lien sera envoyé.';
export const MAGIC_EVENT_TYPE = 'magic_link_request';

/** Empreintes acceptées pour un jeton : HMAC(HASH_PEPPER) en priorité, SHA-256 simple en compatibilité robot. */
export async function tokenHashes(env: Env, token: string): Promise<string[]> {
  const hashes = [await sha256Hex(token)];
  if (hasPepper(env)) {
    const hmac = await hmacSha256Hex(env.HASH_PEPPER as string, token);
    hashes.unshift(hmac);
  }
  return hashes;
}

export async function handleMagicRequest(request: Request, env: Env, db: Db): Promise<Response> {
  const body = await readBodyObject(request, 8192);

  // Anti-énumération : dès que la forme est acceptable, la réponse est toujours la même.
  const slug = body.slug;
  if (honeypotTriggered(body)) return jsonResponse({ ok: true, message: MAGIC_REQUEST_MESSAGE });
  if (!(await verifyTurnstile(env, turnstileToken(body)))) {
    throw new HttpError(403, 'Vérification anti-robot refusée.');
  }
  if (!isSlug(slug)) return jsonResponse({ ok: true, message: MAGIC_REQUEST_MESSAGE });

  const producer = await db.queryOne<{ id: number | string }>(
    `select id from public.producers
      where slug = $1 and status in ('PUBLISHED', 'SUSPENDED')`,
    [slug],
  );
  if (producer) {
    const recent = await db.queryOne<{ n: number }>(
      `select count(*)::int as n from public.magic_links
        where producer_id = $1 and requested_at > now() - interval '1 day'`,
      [producer.id],
    );
    if ((recent?.n ?? 0) < 2) {
      await db.query('insert into public.magic_links (producer_id, token_hash) values ($1, null)', [producer.id]);
      // Aucun slug ni aucune donnée dans la charge utile publique ; le robot lit magic_links en attente.
      await dispatchRepositoryEvent(env, MAGIC_EVENT_TYPE);
    }
  }
  return jsonResponse({ ok: true, message: MAGIC_REQUEST_MESSAGE });
}

// ---------------------------------------------------------------------------
// Champs modifiables directement (04 §8.5) et champs soumis à vérification.
// ---------------------------------------------------------------------------

const DIRECT_TEXT_FIELDS: Record<string, number> = {
  opening_hours: 2000,
  delivery_info: 2000,
  products_other: 500,
};

const SENSITIVE_DIET_FIELDS = ['diet_details', 'finishing_protocol'] as const;
const SENSITIVE_CONTACT_FIELDS = ['public_email', 'public_phone'] as const;

export interface MagicFieldsResult {
  /** Colonnes producers modifiables directement (noms SQL = noms de champs). */
  direct: Record<string, unknown>;
  /** Champ sensible -> kind de feedback à créer (jamais appliqué directement). */
  sensitive: Array<{ field: string; value: unknown; kind: 'DIET_CHANGE' | 'CORRECTION' }>;
  errors: string[];
}

function triState(value: unknown, field: string, errors: string[]): unknown {
  if (value === undefined) return undefined;
  if (value === null || value === '') return 'UNKNOWN';
  if (typeof value === 'string' && (TRI_STATE as readonly string[]).includes(value)) return value;
  errors.push(`Valeur invalide pour ${field}.`);
  return undefined;
}

function saleTriState(value: unknown): unknown {
  // Les anciens formulaires « Oui/Non » booléens sont acceptés et traduits.
  if (value === true) return 'YES';
  if (value === false) return 'NO';
  return value;
}

function sanitizeSalesPoints(value: unknown, errors: string[]): unknown {
  if (value === undefined) return undefined;
  if (value === null) return [];
  if (!Array.isArray(value) || value.length > 20) {
    errors.push('Points de vente invalides.');
    return undefined;
  }
  const out: Array<Record<string, string>> = [];
  for (const item of value) {
    if (item === null || typeof item !== 'object' || Array.isArray(item)) {
      errors.push('Point de vente invalide.');
      return undefined;
    }
    const point = item as Record<string, unknown>;
    const clean: Record<string, string> = {};
    for (const key of ['name', 'address'] as const) {
      const text = optionalText(point[key], 300);
      if (point[key] !== undefined && point[key] !== null && point[key] !== '' && text === null) {
        errors.push(`Point de vente : ${key} invalide.`);
        return undefined;
      }
      if (text !== null) clean[key] = text;
    }
    const url = optionalText(point.url, 2048);
    if (url !== null) {
      if (!isHttpUrl(url)) {
        errors.push('Point de vente : lien invalide.');
        return undefined;
      }
      clean.url = url;
    }
    out.push(clean);
  }
  return out;
}

/** Validation pure des champs du formulaire éleveur (testable sans base). */
export function validateMagicFields(input: Record<string, unknown>): MagicFieldsResult {
  const errors: string[] = [];
  const direct: Record<string, unknown> = {};
  const sensitive: MagicFieldsResult['sensitive'] = [];

  // Synonymes tolérés pour les champs sensibles.
  const fields: Record<string, unknown> = { ...input };
  if (fields.public_email === undefined && fields.email !== undefined) fields.public_email = fields.email;
  if (fields.public_phone === undefined && fields.phone !== undefined) fields.public_phone = fields.phone;
  delete fields.email;
  delete fields.phone;

  for (const [field, max] of Object.entries(DIRECT_TEXT_FIELDS)) {
    const raw = fields[field];
    if (raw === undefined) continue;
    const text = optionalText(raw, max);
    if (raw !== null && raw !== '' && text === null) errors.push(`${field} invalide ou trop long.`);
    else direct[field] = text;
    delete fields[field];
  }

  if (fields.products !== undefined) {
    const products = enumArray(fields.products, PRODUCT_CODES, 10);
    if (products === null) errors.push('Produits invalides.');
    else direct.products = products;
    delete fields.products;
  }

  if (fields.stock_out_until !== undefined) {
    const raw = fields.stock_out_until;
    if (raw === null || raw === '') direct.stock_out_until = null;
    else if (isDateOnly(raw)) direct.stock_out_until = raw;
    else errors.push('Date de rupture de stock invalide (AAAA-MM-JJ).');
    delete fields.stock_out_until;
  }

  for (const field of ['direct_sale', 'online_order', 'delivery', 'farm_stay'] as const) {
    if (fields[field] !== undefined) {
      const parsed = triState(saleTriState(fields[field]), field, errors);
      if (parsed !== undefined) direct[field] = parsed;
      delete fields[field];
    }
  }

  if (fields.farm_stay_types !== undefined) {
    const types = enumArray(fields.farm_stay_types, FARM_STAY_TYPES, 3);
    if (types === null) errors.push('Types de logement invalides.');
    else direct.farm_stay_types = types;
    delete fields.farm_stay_types;
  }

  if (fields.farm_stay_url !== undefined) {
    const raw = fields.farm_stay_url;
    const url = optionalText(raw, 2048);
    if (raw === null || raw === '') direct.farm_stay_url = null;
    else if (url !== null && isHttpUrl(url)) direct.farm_stay_url = url;
    else errors.push('Lien de logement invalide.');
    delete fields.farm_stay_url;
  }

  if (fields.sales_points !== undefined) {
    const points = sanitizeSalesPoints(fields.sales_points, errors);
    if (points !== undefined) direct.sales_points = points;
    delete fields.sales_points;
  }

  for (const field of SENSITIVE_DIET_FIELDS) {
    if (fields[field] !== undefined) {
      const text = optionalText(fields[field], 4000);
      if (text === null) errors.push(`${field} invalide.`);
      else sensitive.push({ field, value: text, kind: 'DIET_CHANGE' });
      delete fields[field];
    }
  }
  for (const field of SENSITIVE_CONTACT_FIELDS) {
    if (fields[field] !== undefined) {
      const raw = fields[field];
      if (field === 'public_email') {
        if (raw === null || raw === '') sensitive.push({ field, value: null, kind: 'CORRECTION' });
        else if (isValidEmail(raw)) sensitive.push({ field, value: String(raw).trim().toLowerCase(), kind: 'CORRECTION' });
        else errors.push('Adresse e-mail invalide.');
      } else {
        const text = optionalText(raw, 100);
        if (raw !== null && raw !== '' && text === null) errors.push('Téléphone invalide.');
        else sensitive.push({ field, value: text, kind: 'CORRECTION' });
      }
      delete fields[field];
    }
  }

  // Tout le reste est refusé : on n'applique jamais un champ inconnu.
  const unknown = Object.keys(fields).filter((k) => k !== 'token' && k !== 'slug' && k !== '_csrf');
  if (unknown.length > 0) errors.push(`Champs non acceptés : ${unknown.join(', ')}.`);

  return { direct, sensitive, errors };
}

export async function handleMagicSubmit(request: Request, env: Env, db: Db): Promise<Response> {
  const body = await readBodyObject(request, 32768);
  const token = body.token;
  if (typeof token !== 'string' || token.length < 8 || token.length > 512 || /\s/.test(token)) {
    throw new HttpError(400, 'Lien invalide ou expiré.');
  }
  const fieldsRaw = (body.fields ?? {}) as unknown;
  if (fieldsRaw === null || typeof fieldsRaw !== 'object' || Array.isArray(fieldsRaw)) {
    throw new HttpError(400, 'Formulaire invalide.');
  }
  const parsed = validateMagicFields(fieldsRaw as Record<string, unknown>);
  if (parsed.errors.length > 0) throw new HttpError(400, parsed.errors.join(' '));
  if (Object.keys(parsed.direct).length === 0 && parsed.sensitive.length === 0) {
    throw new HttpError(400, 'Aucune modification.');
  }

  const hashes = await tokenHashes(env, token);
  const link = await db.queryOne<{ id: number | string; producer_id: number | string; slug: string; status: string }>(
    `select m.id, m.producer_id, p.slug, p.status
       from public.magic_links m join public.producers p on p.id = m.producer_id
      where m.token_hash = any($1::text[])
        and m.used_at is null and m.expires_at is not null and m.expires_at > now()
        and p.status in ('PUBLISHED', 'SUSPENDED')`,
    [hashes],
  );
  if (!link) throw new HttpError(403, 'Lien invalide ou expiré.');

  const slugField = body.slug;
  if (slugField !== undefined && slugField !== link.slug) {
    throw new HttpError(403, 'Lien invalide ou expiré.');
  }

  // Consommation atomique (usage unique) AVANT toute modification.
  const claimed = await db.queryOne<{ id: string }>(
    `update public.magic_links set used_at = now()
      where id = $1 and used_at is null and expires_at > now()
      returning id`,
    [link.id],
  );
  if (!claimed) throw new HttpError(403, 'Lien invalide ou expiré.');

  const statements: Array<{ text: string; params?: unknown[] }> = [];
  const columns = Object.keys(parsed.direct);
  if (columns.length > 0) {
    const assignments = columns.map((col, i) => `${col} = $${i + 2}`).join(', ');
    const params: unknown[] = [link.producer_id, ...columns.map((c) => {
      const v = parsed.direct[c];
      return Array.isArray(v) || (v !== null && typeof v === 'object') ? JSON.stringify(v) : v;
    })];
    // sales_points est jsonb ; les tableaux ci-dessus restent des paramètres tableau pour les colonnes text[]/enum[].
    columns.forEach((col, i) => {
      if (col === 'sales_points') params[i + 1] = JSON.stringify(parsed.direct[col]);
      else if (col === 'products' || col === 'farm_stay_types') params[i + 1] = parsed.direct[col];
    });
    statements.push({
      text: `update public.producers set ${assignments} where id = $1`,
      params,
    });
  }
  if (parsed.sensitive.length > 0) {
    const kind = parsed.sensitive.some((s) => s.kind === 'DIET_CHANGE') ? 'DIET_CHANGE' : 'CORRECTION';
    const summary = parsed.sensitive
      .map((s) => `${s.field} = ${typeof s.value === 'string' ? s.value : '(vide)'}`)
      .join(' ; ')
      .slice(0, 3900);
    statements.push({
      text: `insert into public.user_feedback (producer_id, kind, message, state)
             values ($1, $2, $3, 'NEW')`,
      params: [
        link.producer_id,
        kind,
        `Modification demandée via lien éleveur (vérification requise, aucun changement appliqué) : ${summary}`,
      ],
    });
  }
  // Le journal note l'auteur PRODUCER grâce au réglage local de la transaction (R18).
  await db.withActor('PRODUCER', statements);
  return jsonResponse({ ok: true, message: 'Merci. Nous vérifions avant toute modification.' });
}
