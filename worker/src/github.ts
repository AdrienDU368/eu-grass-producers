// Déclenchements GitHub Actions (dispatch). Aucune donnée de ferme dans la charge utile :
// les exécutions sont publiques (04 §8.5). Le robot concerné relit la base.
import type { Env } from './env.js';

function repoOf(env: Env): string | null {
  const repo = env.GITHUB_REPO?.trim() ?? '';
  return /^[\w.-]+\/[\w.-]+$/.test(repo) ? repo : null;
}

async function dispatch(env: Env, path: string, payload: unknown, label: string): Promise<boolean> {
  const repo = repoOf(env);
  const token = env.GITHUB_DISPATCH_TOKEN?.trim();
  if (!repo || !token) {
    console.error(`github_dispatch_unconfigured target=${label}`);
    return false;
  }
  try {
    const res = await fetch(`https://api.github.com/repos/${repo}/${path}`, {
      method: 'POST',
      headers: {
        authorization: `Bearer ${token}`,
        accept: 'application/vnd.github+json',
        'content-type': 'application/json',
        'user-agent': 'eu-grass-producers-worker',
      },
      body: JSON.stringify(payload),
    });
    if (!res.ok) {
      console.error(`github_dispatch_failed target=${label} status=${res.status}`);
      return false;
    }
    return true;
  } catch {
    console.error(`github_dispatch_failed target=${label}`);
    return false;
  }
}

/** Événement de dépôt générique (aucune charge utile sensible). */
export function dispatchRepositoryEvent(env: Env, eventType: string): Promise<boolean> {
  return dispatch(env, 'dispatches', { event_type: eventType }, 'repository_dispatch');
}

/** Déclenchement d'un fichier workflow précis (liste blanche vérifiée par l'appelant). */
export function dispatchWorkflow(env: Env, workflowFile: string, inputs?: Record<string, string>): Promise<boolean> {
  const ref = env.GITHUB_REF?.trim() || 'main';
  const payload: Record<string, unknown> = { ref };
  if (inputs && Object.keys(inputs).length > 0) payload.inputs = inputs;
  return dispatch(env, `actions/workflows/${workflowFile}/dispatches`, payload, workflowFile);
}
