// Worker EU Grass Producers — formulaires publics, lien unique éleveur, administration.
// Aucune IA, aucune lecture de site ici : le Worker écrit seulement dans la base (04 §17 du site, 05 §13.3).
import { handleAdminApi } from './admin/api.js';
import { renderAdminPage } from './admin/page.js';
import { getSession, handleCallback, handleLogin, handleLogout, requireCsrf } from './auth.js';
import { createDb } from './db.js';
import type { Env } from './env.js';
import { handleFeedback, handleSearchLog } from './forms.js';
import { esc, htmlResponse, HttpError, jsonResponse, readBodyObject } from './http.js';
import { handleMagicRequest, handleMagicSubmit } from './magic.js';

function notFoundHtml(): string {
  return `<!doctype html><html lang="fr"><head><meta charset="utf-8"><title>Page introuvable</title>
<meta name="robots" content="noindex">
<style>body{margin:0;font:400 16px/1.5 system-ui,sans-serif;color:#161513}main{max-width:68ch;margin:48px auto;padding:0 16px}h1{font-family:Georgia,serif;font-weight:400}</style>
</head><body><main><h1>Page introuvable</h1><p>Cette adresse n’existe pas.</p></main></body></html>`;
}

async function requireDb(env: Env) {
  return createDb(env);
}

export default {
  async fetch(request: Request, env: Env): Promise<Response> {
    const url = new URL(request.url);
    const path = url.pathname;
    const method = request.method.toUpperCase();

    try {
      // --- Santé ---
      if (path === '/healthz' && method === 'GET') {
        return jsonResponse({ ok: true });
      }

      // --- Formulaires publics ---
      if (path === '/api/feedback') {
        if (method !== 'POST') throw new HttpError(405, 'Méthode non autorisée.');
        return await handleFeedback(request, env, await requireDb(env));
      }
      if (path === '/api/search-log') {
        if (method !== 'POST') throw new HttpError(405, 'Méthode non autorisée.');
        return await handleSearchLog(request, env, await requireDb(env));
      }
      if (path === '/api/magic/request') {
        if (method !== 'POST') throw new HttpError(405, 'Méthode non autorisée.');
        return await handleMagicRequest(request, env, await requireDb(env));
      }
      if (path === '/api/magic/submit') {
        if (method !== 'POST') throw new HttpError(405, 'Méthode non autorisée.');
        return await handleMagicSubmit(request, env, await requireDb(env));
      }

      // --- Connexion administrateur ---
      if (path === '/admin/login') {
        if (method !== 'GET') throw new HttpError(405, 'Méthode non autorisée.');
        return await handleLogin(request, env);
      }
      if (path === '/admin/callback') {
        if (method !== 'GET') throw new HttpError(405, 'Méthode non autorisée.');
        return await handleCallback(request, env);
      }
      if (path === '/admin/logout') {
        if (method !== 'POST') throw new HttpError(405, 'Méthode non autorisée.');
        const session = await getSession(request, env);
        if (session) {
          const body = await readBodyObject(request, 8192).catch(() => ({}));
          await requireCsrf(request, env, session, body);
        }
        return handleLogout();
      }

      // --- Administration : session vérifiée à chaque requête ---
      if (path === '/admin' || path === '/admin/') {
        if (method !== 'GET') throw new HttpError(405, 'Méthode non autorisée.');
        const session = await getSession(request, env);
        if (!session) {
          return new Response(null, {
            status: 302,
            headers: { Location: '/admin/login', 'Cache-Control': 'no-store' },
          });
        }
        return await renderAdminPage(request, env, await requireDb(env), session);
      }
      if (path.startsWith('/admin/api/')) {
        const rest = path.slice('/admin/api/'.length).split('/').filter((s) => s !== '').map(decodeURIComponent);
        // Session vérifiée avant même la construction du client de base.
        if (!(await getSession(request, env))) throw new HttpError(401, 'Connexion administrateur requise.');
        return await handleAdminApi(request, env, await requireDb(env), rest);
      }

      // --- Le reste n'existe pas dans le Worker (le site statique répond ailleurs) ---
      if (path.startsWith('/api/') || path.startsWith('/admin')) {
        return jsonResponse({ ok: false, error: 'Route introuvable.' }, 404);
      }
      return htmlResponse(notFoundHtml(), 404);
    } catch (err) {
      if (err instanceof HttpError) {
        const isAdminPage = path === '/admin' || path === '/admin/';
        if (isAdminPage && err.status === 401) {
          return new Response(null, { status: 302, headers: { Location: '/admin/login' } });
        }
        return jsonResponse({ ok: false, error: err.message }, err.status);
      }
      // Erreur interne : rien de sensible dans la réponse ni dans les journaux.
      console.error(`worker_error path=${esc(path)} method=${method}`);
      return jsonResponse({ ok: false, error: 'Erreur interne. Merci de réessayer plus tard.' }, 500);
    }
  },
};
