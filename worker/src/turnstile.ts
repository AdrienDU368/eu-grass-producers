// Vérification Turnstile côté serveur (siteverify). Absent ou invalide = refus (05 §13.2).
import type { Env } from './env.js';

const SITEVERIFY_URL = 'https://challenges.cloudflare.com/turnstile/v0/siteverify';

export async function verifyTurnstile(env: Env, token: unknown): Promise<boolean> {
  const secret = env.TURNSTILE_SECRET_KEY;
  if (!secret || typeof token !== 'string' || token.trim() === '') return false;
  try {
    const body = new URLSearchParams();
    body.set('secret', secret);
    body.set('response', token.trim());
    const res = await fetch(SITEVERIFY_URL, {
      method: 'POST',
      headers: { 'content-type': 'application/x-www-form-urlencoded' },
      body,
    });
    if (!res.ok) return false;
    const data = (await res.json()) as { success?: unknown };
    return data.success === true;
  } catch {
    console.error('turnstile_verify_failed');
    return false;
  }
}

/** Noms de champ acceptés selon le formulaire du site. */
export function turnstileToken(body: Record<string, unknown>): unknown {
  return body.turnstile_token ?? body['cf-turnstile-response'] ?? body.turnstileResponse ?? body.turnstile;
}

/** Champ piège (honeypot) : invisible pour une personne, rempli par les robots. */
const HONEYPOT_FIELDS = ['website', 'hp_url', 'honeypot', 'company_website', 'homepage_url'] as const;

export function honeypotTriggered(body: Record<string, unknown>): boolean {
  return HONEYPOT_FIELDS.some((field) => {
    const value = body[field];
    return typeof value === 'string' && value.trim() !== '';
  });
}
