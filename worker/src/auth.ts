// Connexion GitHub OAuth de l'administrateur unique (05 §17) :
// - state aléatoire, cookie signé HttpOnly/Secure/SameSite=Lax, 10 minutes ;
// - seul l'identifiant numérique ADMIN_GITHUB_ID est accepté ;
// - session signée de 12 heures, vérifiée à chaque requête ;
// - jeton anti-CSRF dérivé de la session, exigé sur chaque mutation.
import { hmacSha256Hex, randomHex, safeEqual, signPayload, verifySignedPayload } from './crypto.js';
import type { Env } from './env.js';
import { clearCookie, HttpError, jsonResponse, parseCookies, redirectResponse, serializeCookie } from './http.js';
import { hasSessionSecret } from './env.js';

export const SESSION_COOKIE = 'egp_admin';
export const OAUTH_STATE_COOKIE = 'egp_oauth_state';
const SESSION_SECONDS = 12 * 3600;
const OAUTH_STATE_SECONDS = 600;

export interface AdminSession {
  githubId: string;
  /** Valeur signée du cookie de session (base du jeton CSRF). */
  raw: string;
}

function adminId(env: Env): string | null {
  const id = env.ADMIN_GITHUB_ID?.trim() ?? '';
  return /^\d+$/.test(id) ? id : null;
}

async function issueCookie(
  env: Env,
  prefix: string,
  payload: string,
  name: string,
  maxAge: number,
): Promise<string> {
  const signed = await signPayload(env.SESSION_SECRET as string, prefix, payload);
  return serializeCookie(name, signed, maxAge);
}

export async function getSession(request: Request, env: Env): Promise<AdminSession | null> {
  if (!hasSessionSecret(env)) return null;
  const expected = adminId(env);
  if (!expected) return null;
  const raw = parseCookies(request.headers.get('cookie')).get(SESSION_COOKIE);
  if (!raw) return null;
  const payload = await verifySignedPayload(env.SESSION_SECRET as string, 'session', raw);
  if (!payload) return null;
  const [githubId, expText] = payload.split('.');
  const exp = Number(expText);
  if (githubId !== expected || !Number.isFinite(exp) || exp <= Math.floor(Date.now() / 1000)) return null;
  return { githubId, raw };
}

export async function requireSession(request: Request, env: Env): Promise<AdminSession> {
  const session = await getSession(request, env);
  if (!session) throw new HttpError(401, 'Connexion administrateur requise.');
  return session;
}

export async function csrfToken(env: Env, session: AdminSession): Promise<string> {
  return hmacSha256Hex(env.SESSION_SECRET as string, `csrf:${session.raw}`);
}

export async function requireCsrf(
  request: Request,
  env: Env,
  session: AdminSession,
  body?: Record<string, unknown>,
): Promise<void> {
  const headerToken = request.headers.get('x-csrf-token') ?? '';
  const bodyTokenRaw = body?._csrf ?? body?.csrf_token ?? body?.csrfToken;
  const provided = headerToken !== '' ? headerToken : typeof bodyTokenRaw === 'string' ? bodyTokenRaw : '';
  const expected = await csrfToken(env, session);
  if (!provided || !safeEqual(provided, expected)) {
    throw new HttpError(403, 'Jeton de sécurité absent ou invalide.');
  }
}

export function handleLogin(request: Request, env: Env): Promise<Response> {
  return (async () => {
    if (!hasSessionSecret(env) || !env.GITHUB_OAUTH_CLIENT_ID) {
      throw new HttpError(500, 'Administration non configurée.');
    }
    const state = randomHex(32);
    const exp = Math.floor(Date.now() / 1000) + OAUTH_STATE_SECONDS;
    const cookie = await issueCookie(env, 'oauth-state', `${state}.${exp}`, OAUTH_STATE_COOKIE, OAUTH_STATE_SECONDS);
    const origin = new URL(request.url).origin;
    const params = new URLSearchParams({
      client_id: env.GITHUB_OAUTH_CLIENT_ID,
      redirect_uri: `${origin}/admin/callback`,
      scope: 'read:user',
      state,
    });
    return redirectResponse(`https://github.com/login/oauth/authorize?${params.toString()}`, [cookie], 302);
  })();
}

interface GithubTokenResponse {
  access_token?: unknown;
}
interface GithubUserResponse {
  id?: unknown;
}

export async function handleCallback(request: Request, env: Env): Promise<Response> {
  const url = new URL(request.url);
  const code = url.searchParams.get('code') ?? '';
  const state = url.searchParams.get('state') ?? '';
  if (!hasSessionSecret(env) || !env.GITHUB_OAUTH_CLIENT_ID || !env.GITHUB_OAUTH_CLIENT_SECRET) {
    throw new HttpError(500, 'Administration non configurée.');
  }
  const expectedId = adminId(env);
  if (!expectedId) throw new HttpError(403, 'Accès refusé.');

  const stateCookie = parseCookies(request.headers.get('cookie')).get(OAUTH_STATE_COOKIE) ?? '';
  const statePayload = await verifySignedPayload(env.SESSION_SECRET as string, 'oauth-state', stateCookie);
  const [cookieState, expText] = statePayload?.split('.') ?? [];
  const exp = Number(expText);
  if (!state || cookieState !== state || !Number.isFinite(exp) || exp <= Math.floor(Date.now() / 1000)) {
    return jsonResponse({ ok: false, error: 'État de connexion invalide.' }, 400);
  }
  if (!code) return jsonResponse({ ok: false, error: 'Code de connexion absent.' }, 400);

  const origin = url.origin;
  let accessToken: string;
  try {
    const tokenRes = await fetch('https://github.com/login/oauth/access_token', {
      method: 'POST',
      headers: { accept: 'application/json', 'content-type': 'application/json' },
      body: JSON.stringify({
        client_id: env.GITHUB_OAUTH_CLIENT_ID,
        client_secret: env.GITHUB_OAUTH_CLIENT_SECRET,
        code,
        redirect_uri: `${origin}/admin/callback`,
      }),
    });
    const tokenData = (await tokenRes.json()) as GithubTokenResponse;
    if (!tokenRes.ok || typeof tokenData.access_token !== 'string' || tokenData.access_token === '') {
      throw new Error('oauth_exchange_failed');
    }
    accessToken = tokenData.access_token;
  } catch {
    console.error('oauth_exchange_failed');
    return jsonResponse({ ok: false, error: 'Connexion refusée.' }, 403);
  }

  let githubId: string;
  try {
    const userRes = await fetch('https://api.github.com/user', {
      headers: {
        authorization: `Bearer ${accessToken}`,
        accept: 'application/vnd.github+json',
        'user-agent': 'eu-grass-producers-worker',
      },
    });
    const user = (await userRes.json()) as GithubUserResponse;
    if (!userRes.ok || typeof user.id !== 'number') throw new Error('oauth_user_failed');
    githubId = String(user.id);
  } catch {
    console.error('oauth_user_failed');
    return jsonResponse({ ok: false, error: 'Connexion refusée.' }, 403);
  }

  if (githubId !== expectedId) {
    // Aucune information sur le compte refusé dans les journaux.
    console.error('oauth_not_admin');
    return jsonResponse({ ok: false, error: 'Accès refusé.' }, 403);
  }

  const expSession = Math.floor(Date.now() / 1000) + SESSION_SECONDS;
  const sessionCookie = await issueCookie(
    env,
    'session',
    `${githubId}.${expSession}`,
    SESSION_COOKIE,
    SESSION_SECONDS,
  );
  return redirectResponse('/admin', [sessionCookie, clearCookie(OAUTH_STATE_COOKIE)], 303);
}

export function handleLogout(): Response {
  return redirectResponse('/admin/login', [clearCookie(SESSION_COOKIE), clearCookie(OAUTH_STATE_COOKIE)], 303);
}
