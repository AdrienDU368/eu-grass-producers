// Validation stricte des entrées. Codes alignés sur db/migrations/0001_init.sql
// et site/src/types/producer.ts. Fonctions pures (testables sans base).

export const FEEDBACK_KINDS = [
  'CRITERIA_BREACH', 'CLOSED', 'CORRECTION', 'DIET_CHANGE', 'NEW_PRODUCER',
  'REGISTER_MY_FARM', 'PROFILE_DELETION', 'REEVALUATION', 'IDEA',
] as const;
export const PRODUCER_STATUSES = ['CANDIDATE', 'PENDING_EMAIL', 'PUBLISHED', 'REJECTED', 'SUSPENDED'] as const;
export const TRI_STATE = ['YES', 'NO', 'UNKNOWN'] as const;
export const PRODUCT_CODES = ['VIANDE', 'LAIT', 'FROMAGE', 'AUTRE_PRODUIT'] as const;
export const FARM_STAY_TYPES = ['CHAMBRE_HOTES', 'GITE', 'CAMPING'] as const;
export const GRAIN_POLICIES = ['STRICTLY_FORBIDDEN', 'TOLERATED_OR_ALLOWED', 'UNKNOWN'] as const;
export const SOURCE_KINDS = ['LABEL', 'ASSOCIATION', 'DIRECTORY', 'OPEN_DATA', 'ALERT'] as const;
export const SPECIES_CODES = ['BOVIN', 'OVIN', 'CAPRIN', 'AUTRE_HERBIVORE'] as const;
export const FEEDBACK_STATES = ['NEW', 'IN_REVIEW', 'ACCEPTED', 'REFUSED', 'SPAM', 'DUPLICATE'] as const;
export const EU_COUNTRIES = [
  'AT', 'BE', 'BG', 'HR', 'CY', 'CZ', 'DK', 'EE', 'FI', 'FR', 'DE', 'GR', 'HU', 'IE',
  'IT', 'LV', 'LT', 'LU', 'MT', 'NL', 'PL', 'PT', 'RO', 'SK', 'SI', 'ES', 'SE',
] as const;
export const ROBOTS = ['DISCOVERY', 'AUDIT', 'EMAILS', 'PUBLISH', 'ANALYST', 'BACKUP', 'LABELS'] as const;

/** Robot -> fichier workflow (04 §1). Seules ces valeurs sont acceptées en dispatch. */
export const WORKFLOW_BY_ROBOT: Record<string, string> = {
  DISCOVERY: '01_drip_discovery.yml',
  AUDIT: '02_periodic_audit.yml',
  EMAILS: '03_email_pipeline.yml',
  ANALYST: '04_community_and_product_analyst.yml',
  BACKUP: '05_backup.yml',
  PUBLISH: '06_publish.yml',
  LABELS: '07_monthly_labels.yml',
};
export const WORKFLOW_FILES = Object.values(WORKFLOW_BY_ROBOT);

export function isOneOf<T extends readonly string[]>(value: unknown, allowed: T): value is T[number] {
  return typeof value === 'string' && (allowed as readonly string[]).includes(value);
}

export function trimmedString(value: unknown, maxLength: number): string | null {
  if (typeof value !== 'string') return null;
  const t = value.trim();
  return t.length <= maxLength ? t : null;
}

/** Chaîne non vide, ou null si absente/vide ; null est aussi retourné si trop longue (l'appelant lève une erreur). */
export function optionalText(value: unknown, maxLength: number): string | null {
  if (value === undefined || value === null || value === '') return null;
  if (typeof value !== 'string') return null;
  const t = value.trim();
  return t === '' ? null : t;
}

export function isSlug(value: unknown): value is string {
  return typeof value === 'string' && /^[a-z0-9]+(-[a-z0-9]+)*$/.test(value) && value.length <= 120;
}

/** Liens http/https uniquement (05 §13.2). Rejette identifiants intégrés et contrôles. */
export function isHttpUrl(value: unknown): value is string {
  if (typeof value !== 'string' || value.length === 0 || value.length > 2048) return false;
  if (/[\s\u0000-\u001f\u007f]/.test(value)) return false;
  try {
    const u = new URL(value);
    if (u.protocol !== 'http:' && u.protocol !== 'https:') return false;
    if (u.username !== '' || u.password !== '') return false;
    return u.hostname.includes('.') || u.hostname === 'localhost';
  } catch {
    return false;
  }
}

export function isValidEmail(value: unknown): value is string {
  if (typeof value !== 'string' || value.length > 254) return false;
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(value.trim());
}

const EMAIL_RE = /[^\s@<>()[\]\\.,;:"]+@[^\s@<>()[\]\\.,;:"]+\.[^\s@<>()[\]\\.,;:"]+/;

/** Détecte un e-mail ou un numéro de téléphone plausible (≥ 8 chiffres). */
export function containsEmailOrPhone(text: string): boolean {
  if (EMAIL_RE.test(text)) return true;
  const phoneish = text.match(/\+?[\d\s()./-]{7,}\d/g) ?? [];
  return phoneish.some((chunk) => (chunk.match(/\d/g) ?? []).length >= 8);
}

export function isLanguageCode(value: unknown): value is string {
  return typeof value === 'string' && /^[a-z]{2,3}(-[A-Za-z]{2,4})?$/.test(value) && value.length <= 10;
}

export function parseBool(value: unknown): boolean {
  return value === true || value === 'true' || value === 'on' || value === '1' || value === 1;
}

export function parsePositiveInt(value: unknown): number | null {
  if (typeof value === 'number' && Number.isSafeInteger(value) && value > 0) return value;
  if (typeof value === 'string' && /^\d+$/.test(value.trim())) {
    const n = Number(value.trim());
    if (Number.isSafeInteger(n) && n > 0) return n;
  }
  return null;
}

/** Date calendaire réelle au format AAAA-MM-JJ. */
export function isDateOnly(value: unknown): value is string {
  if (typeof value !== 'string' || !/^\d{4}-\d{2}-\d{2}$/.test(value)) return false;
  const [y, m, d] = value.split('-').map(Number);
  const date = new Date(Date.UTC(y, m - 1, d));
  return date.getUTCFullYear() === y && date.getUTCMonth() === m - 1 && date.getUTCDate() === d;
}

/** Sous-ensemble dédoublonné d'un tableau de codes, ou null si une valeur est hors liste. */
export function enumArray(value: unknown, allowed: readonly string[], maxItems: number): string[] | null {
  if (value === undefined || value === null) return [];
  if (!Array.isArray(value) || value.length > maxItems) return null;
  const out: string[] = [];
  for (const item of value) {
    if (typeof item !== 'string' || !allowed.includes(item)) return null;
    if (!out.includes(item)) out.push(item);
  }
  return out;
}
