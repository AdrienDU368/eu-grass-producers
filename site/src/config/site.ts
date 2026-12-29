// Réglages du site — nom provisoire (D5), domaine à confirmer avant mise en service.
export const SITE_NAME = 'EU Grass Producers';
export const SITE_URL = 'https://eu-grass-producers.eu';
export const LANGUAGES = ['fr', 'en', 'de', 'nl', 'es', 'it'] as const;
export type Lang = (typeof LANGUAGES)[number];
export const DEFAULT_LANG: Lang = 'fr';
export const MAP_STYLE_URL = 'https://tiles.openfreemap.org/styles/positron';
// Clé publique Turnstile : à fournir via PUBLIC_TURNSTILE_SITE_KEY (clé de test Cloudflare sinon).
export const TURNSTILE_SITE_KEY =
  (import.meta.env.PUBLIC_TURNSTILE_SITE_KEY as string | undefined) ?? '1x00000000000000000000AA';
