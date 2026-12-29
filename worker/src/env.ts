/** Bindings et secrets du Worker. Les secrets n'existent que côté Cloudflare (jamais dans le dépôt). */
export interface Env {
  DATABASE_URL_WORKER?: string;
  TURNSTILE_SECRET_KEY?: string;
  GITHUB_OAUTH_CLIENT_ID?: string;
  GITHUB_OAUTH_CLIENT_SECRET?: string;
  ADMIN_GITHUB_ID?: string;
  SESSION_SECRET?: string;
  GITHUB_DISPATCH_TOKEN?: string;
  HASH_PEPPER?: string;
  /** « owner/repo » — variable non secrète, ou secret si préféré. */
  GITHUB_REPO?: string;
  GITHUB_REF?: string;
}

export function hasPepper(env: Env): boolean {
  return typeof env.HASH_PEPPER === 'string' && env.HASH_PEPPER.length >= 16;
}

export function hasSessionSecret(env: Env): boolean {
  return typeof env.SESSION_SECRET === 'string' && env.SESSION_SECRET.length >= 16;
}
