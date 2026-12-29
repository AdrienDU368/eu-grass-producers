// Page /admin sobre, en français, sans script ni ressource externe.
// Couleurs : uniquement les variables de docs_init/06 §6 et §3.1 (statuts d'administration).
import type { AdminSession } from '../auth.js';
import { csrfToken } from '../auth.js';
import type { Db, Row } from '../db.js';
import type { Env } from '../env.js';
import { esc, htmlResponse } from '../http.js';
import { PRODUCER_STATUSES, WORKFLOW_BY_ROBOT, WORKFLOW_FILES } from '../validate.js';
import {
  getAudit, getCountsByStatus, getFeedbackList, getLabels, getMapProducers, getQuotas,
  getRegions, getReviewCases, getRobots, getSettings, getSources, type ReviewCase,
} from './api.js';

const CSS = `
:root{
  color-scheme: light;
  --canvas:#ffffff;--canvas-soft:#fbf9f8;--canvas-tint:#f5f4f2;--canvas-warm:#f1efed;
  --hairline:#e4e1dd;--divider:#e9e7e4;--field-border:#8a827b;
  --ink:#161513;--ink-muted:#5c5650;--ink-deep:#211e1c;
  --primary:#312d2a;--primary-pressed:#47423e;
  --link:#006b8f;--focus:#227e9e;--error:#b3301d;
  --gold:#f0cc71;--band-teal:#d6e5e5;--band-forest:#33553c;
  --st-candidate:#5c5650;--st-pending:#8a5300;--st-published:#33553c;--st-rejected:#b3301d;--st-suspended:#161513;
  --serif:Georgia,"Noto Serif","Times New Roman",serif;
  --sans:system-ui,"Segoe UI",Roboto,"Helvetica Neue",Arial,sans-serif;
}
*,*::before,*::after{box-sizing:border-box}
body{margin:0;background:var(--canvas);color:var(--ink);font:400 16px/1.5 var(--sans)}
.wrap{max-width:1280px;margin-inline:auto;padding-inline:16px}
@media(min-width:640px){.wrap{padding-inline:32px}}
h1,h2{font-family:var(--serif);font-weight:400;line-height:1.2;margin:0 0 18px}
h1{font-size:clamp(2rem,1.4rem + 2.6vw,3.5rem)}
h2{font-size:1.75rem;margin-top:48px}
h3{font-size:1.25rem;font-weight:700;line-height:1.3;margin:0 0 8px}
p{margin:0 0 16px;max-width:68ch}
a{color:var(--link);text-underline-offset:.15em}
:focus-visible{outline:3px solid var(--focus);outline-offset:2px}
.band-warm{background:var(--canvas-warm);padding-block:32px}
@media(min-width:640px){.band-warm{padding-block:48px}}
.band-soft{background:var(--canvas-soft);padding-block:48px}
.rule::after{content:"";display:block;width:40px;height:4px;margin-top:18px;background:var(--gold)}
.btn{display:inline-flex;align-items:center;min-height:44px;padding:10px 16px;border:1px solid var(--primary);
 border-radius:4px;background:var(--primary);color:#ffffff;font:600 1rem/1.3 var(--sans);cursor:pointer;text-decoration:none}
.btn:hover,.btn:active{background:var(--primary-pressed)}
.btn-secondary{background:transparent;color:var(--ink);border-color:var(--ink)}
.btn-secondary:hover,.btn-secondary:active{background:var(--canvas-tint)}
label{display:block;font-weight:600;margin-bottom:4px}
input,select,textarea{width:100%;min-height:46px;padding:10px 14px;border:1px solid var(--field-border);
 border-radius:6px;background:var(--canvas);color:var(--ink);font:inherit}
input[type="checkbox"]{width:24px;min-height:24px;height:24px;accent-color:var(--primary)}
form{margin-bottom:16px}
.inline-form{display:inline-flex;flex-wrap:wrap;gap:8px;align-items:end}
.inline-form input,.inline-form select,.inline-form textarea{width:auto}
.note{font-size:.875rem;color:var(--ink-muted)}
.error{color:var(--error);font-weight:600}
.table-scroll{overflow-x:auto}
table{border-collapse:collapse;width:100%}
th{background:var(--canvas-tint);text-align:start}
th,td{padding:12px 16px;border-bottom:1px solid var(--hairline);vertical-align:top}
blockquote{padding:16px 24px;background:var(--canvas-warm);border-radius:8px;font:400 1.125rem/1.5 var(--serif);margin:0 0 8px}
.cols{display:grid;gap:24px;grid-template-columns:minmax(0,1fr)}
@media(min-width:1000px){.cols{grid-template-columns:repeat(3,minmax(0,1fr))}}
.card{background:var(--canvas);border:1px solid var(--hairline);border-radius:8px;padding:24px}
pre{white-space:pre-wrap;background:var(--canvas-tint);padding:12px;border-radius:8px;max-height:320px;overflow:auto}
.st{display:inline-flex;align-items:center;gap:8px;font-weight:600}
.st-candidate{color:var(--st-candidate)}.st-pending{color:var(--st-pending)}
.st-published{color:var(--st-published)}.st-rejected{color:var(--st-rejected)}.st-suspended{color:var(--st-suspended)}
nav a{display:inline-flex;align-items:center;min-height:44px;margin-inline-end:20px;color:var(--ink);text-decoration:none}
nav a:hover{text-decoration:underline}
`;

const STATUS_STYLE: Record<string, { cls: string; shape: string; label: string }> = {
  CANDIDATE: { cls: 'st-candidate', shape: '○', label: 'Candidate' },
  PENDING_EMAIL: { cls: 'st-pending', shape: '▲', label: 'En attente d’e-mail' },
  PUBLISHED: { cls: 'st-published', shape: '●', label: 'Publiée' },
  REJECTED: { cls: 'st-rejected', shape: '✕', label: 'Refusée' },
  SUSPENDED: { cls: 'st-suspended', shape: '■', label: 'Suspendue' },
};

export function statusBadge(status: unknown): string {
  const key = String(status ?? '');
  const meta = STATUS_STYLE[key] ?? { cls: 'st-candidate', shape: '○', label: key };
  return `<span class="st ${meta.cls}">${meta.shape} ${esc(meta.label)}</span>`;
}

const ALLOWED_TARGETS: Record<string, string[]> = {
  CANDIDATE: ['PUBLISHED', 'PENDING_EMAIL', 'REJECTED'],
  PENDING_EMAIL: ['PUBLISHED', 'REJECTED'],
  PUBLISHED: ['PENDING_EMAIL', 'SUSPENDED'],
  SUSPENDED: ['PUBLISHED', 'PENDING_EMAIL', 'REJECTED'],
  REJECTED: ['CANDIDATE'],
};

function csrfField(token: string): string {
  return `<input type="hidden" name="_csrf" value="${esc(token)}">`;
}

function fmt(value: unknown): string {
  if (value === null || value === undefined || value === '') return 'non précisé';
  return esc(String(value));
}

function reviewCaseHtml(c: ReviewCase, token: string): string {
  const pid = esc(c.id);
  const targets = ALLOWED_TARGETS[String(c.status)] ?? [...PRODUCER_STATUSES];
  const evidenceHtml = c.evidence.length === 0
    ? '<p class="note">Aucune citation.</p>'
    : c.evidence.map((e) => `
        <blockquote lang="${esc(e.quote_language)}">« ${esc(e.quote)} »</blockquote>
        <p class="note">${esc(e.kind)} · supports ${esc(Array.isArray(e.supports) ? e.supports.join(', ') : e.supports)}
        · vérifiée ${e.verified_verbatim ? 'oui' : 'non'} · ${fmt(e.last_confirmed_at)}
        ${e.source_url ? `· <a href="${esc(e.source_url)}">source</a>` : ''}</p>`).join('');
  const readingsHtml = c.readings.length === 0
    ? '<p class="note">Aucune lecture d’IA.</p>'
    : c.readings.map((r) => `
        <p><strong>${esc(r.model)}</strong> (${esc(r.provider)}) : ${esc(r.conclusion)} · ${fmt(r.created_at)}</p>
        <details><summary>Voir le détail</summary><pre>${esc(JSON.stringify(r.payload)?.slice(0, 2000))}</pre></details>`).join('');
  const textsHtml = c.texts.length === 0
    ? '<p class="note">Aucun texte lu.</p>'
    : c.texts.map((t) => `
        <p class="note">${fmt(t.source_url)} · ${fmt(t.collected_at)}</p>
        <details><summary>Voir l’extrait lu</summary><pre>${esc(t.body_excerpt)}</pre></details>`).join('');
  return `
  <article class="card">
    <h3>#${pid} — ${esc(c.farm_name)}</h3>
    <p>${statusBadge(c.status)} · ${fmt(c.commune)} (${fmt(c.country_code)}) · priorité ${fmt(c.priority_score)}
    · mode ${fmt(c.validation_mode)}</p>
    <p class="note">Raison de revue : ${fmt(c.review_reason)}<br>
    Finition : ${fmt(c.finishing_protocol)}<br>
    Statut actuel : ${fmt(c.status_reason)}</p>
    <div class="cols">
      <section><h3>Citations</h3>${evidenceHtml}</section>
      <section><h3>Lectures des IA</h3>${readingsHtml}</section>
      <section><h3>Textes lus</h3>${textsHtml}</section>
    </div>
    <form method="post" action="/admin/api/producers/${pid}/status">
      ${csrfField(token)}
      <label for="st-${pid}">Décision (raison obligatoire)</label>
      <select id="st-${pid}" name="status" required>
        ${targets.map((t) => `<option value="${esc(t)}">${esc(STATUS_STYLE[t]?.label ?? t)}</option>`).join('')}
      </select>
      <label for="rs-${pid}">Raison</label>
      <input id="rs-${pid}" name="reason" required maxlength="1000">
      <label><input type="checkbox" name="clear_review" checked> Levé de l’exigence de revue (requis pour publier)</label>
      <p><button class="btn" type="submit">Enregistrer la décision</button></p>
    </form>
  </article>`;
}

export async function renderAdminPage(request: Request, env: Env, db: Db, session: AdminSession): Promise<Response> {
  const token = await csrfToken(env, session);
  const url = new URL(request.url);
  const message = url.searchParams.get('message') ?? '';
  const journalId = url.searchParams.get('producer_id') ?? '';

  const settled = <T,>(p: Promise<T>): Promise<T | null> => p.catch(() => null);
  const [counts, cases, feedback, labels, sources, robots, quotas, settings, mapRows, regions] =
    await Promise.all([
      settled(getCountsByStatus(db)),
      settled(getReviewCases(db, 30)),
      settled(getFeedbackList(db, 'NEW')),
      settled(getLabels(db)),
      settled(getSources(db)),
      settled(getRobots(db)),
      settled(getQuotas(db)),
      settled(getSettings(db)),
      settled(getMapProducers(db, 300)),
      settled(getRegions(db)),
    ]);

  // Suppressions en tête : déjà triées par due_at côté requête (getFeedbackList, état NEW).
  const deletions = (feedback ?? []).filter((f) => f.kind === 'PROFILE_DELETION');

  let journalHtml = '<p class="note">Indiquez un identifiant de ferme pour voir son journal.</p>';
  if (journalId && /^\d+$/.test(journalId)) {
    const rows = await settled(getAudit(db, journalId));
    journalHtml = rows === null
      ? '<p class="error">Journal illisible.</p>'
      : rows.length === 0
        ? '<p class="note">Aucune entrée.</p>'
        : `<div class="table-scroll"><table><thead><tr><th>Date</th><th>Action</th><th>Ancien</th><th>Nouveau</th><th>Acteur</th><th>Raison</th><th>Champs</th></tr></thead><tbody>${
            rows.map((r) => `<tr><td>${fmt(r.created_at)}</td><td>${esc(r.action)}</td><td>${fmt(r.old_status)}</td><td>${fmt(r.new_status)}</td><td>${esc(r.actor)}</td><td>${fmt(r.reason)}</td><td>${esc(Array.isArray(r.changed_fields) ? r.changed_fields.join(', ') : r.changed_fields ?? '')}</td></tr>`).join('')
          }</tbody></table></div>`;
  }

  const settingsValue = (key: string): string => {
    const row = (settings ?? []).find((s) => s.key === key);
    return row?.value === true || row?.value === 'true' ? 'true' : 'false';
  };
  const switchForm = (key: string, label: string): string => `
    <p><strong>${esc(label)}</strong> : ${settingsValue(key) === 'true' ? 'activé' : 'désactivé'}</p>
    <form method="post" action="/admin/api/settings" class="inline-form">
      ${csrfField(token)}
      <input type="hidden" name="key" value="${esc(key)}">
      <label for="sw-${esc(key)}">Nouvelle valeur</label>
      <select id="sw-${esc(key)}" name="value">
        <option value="false"${settingsValue(key) === 'false' ? ' selected' : ''}>false</option>
        <option value="true"${settingsValue(key) === 'true' ? ' selected' : ''}>true</option>
      </select>
      <label><input type="checkbox" name="confirm" required> Je confirme ce changement</label>
      <button class="btn" type="submit">Enregistrer</button>
    </form>`;

  const workflowOptions = WORKFLOW_FILES.map((f) => `<option value="${esc(f)}">${esc(f)}</option>`).join('');

  const html = `<!doctype html>
<html lang="fr">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Administration — EU Grass Producers</title>
<meta name="robots" content="noindex, nofollow">
<style>${CSS}</style>
</head>
<body>
<header><div class="wrap">
<p><strong>EU Grass Producers — administration</strong></p>
<nav aria-label="Sections">
<a href="#review">Cas ambigus</a><a href="#feedback">Signalements</a><a href="#labels">Labels</a>
<a href="#sources">Sources</a><a href="#robots">Robots</a><a href="#quotas">Quotas</a>
<a href="#map">Carte</a><a href="#settings">Interrupteurs</a><a href="#journal">Journal</a>
</nav>
<form method="post" action="/admin/logout" class="inline-form">${csrfField(token)}<button class="btn btn-secondary" type="submit">Se déconnecter</button></form>
</div></header>
<main>
<section class="band-warm"><div class="wrap">
<h1 class="rule">Administration</h1>
${message ? `<p role="status"><strong>${esc(message)}</strong></p>` : ''}
<p class="lead">Chaque décision demande une raison. Les conditions de preuve restent obligatoires, même ici.</p>
</div></section>

<div class="wrap">
<h2>Fermes par statut</h2>
<div class="table-scroll"><table>
<thead><tr><th>Statut</th><th>Nombre</th></tr></thead><tbody>
${(counts ?? []).map((c) => `<tr><td>${statusBadge(c.status)}</td><td>${fmt(c.n)}</td></tr>`).join('') || '<tr><td colspan="2">Aucune ferme.</td></tr>'}
</tbody></table></div>
<p class="note">Légende : ○ candidate · ▲ en attente d’e-mail · ● publiée · ✕ refusée · ■ suspendue.
La carte d’administration ci-dessous liste toutes les fermes avec ces mêmes formes et couleurs.</p>

<h2 id="review">Cas ambigus</h2>
<p>Textes lus, citations et lectures des IA côte à côte. Publier, passer en e-mail ou refuser — toujours avec une raison.</p>
${cases === null ? '<p class="error">Liste illisible.</p>' : cases.length === 0 ? '<p>Aucun cas en attente.</p>' : cases.map((c) => reviewCaseHtml(c, token)).join('')}

<h2 id="feedback">Signalements et ré-évaluations</h2>
${deletions.length ? `<p class="error">Suppressions demandées en tête, avec date limite :</p><ul>${deletions.map((f) => `<li>#${esc(f.id)} — limite ${fmt(f.due_at)} — ${esc(f.message)}</li>`).join('')}</ul>` : ''}
${(feedback ?? []).length === 0 ? '<p>Aucun signalement nouveau.</p>' : (feedback ?? []).map((f) => `
  <article class="card">
    <h3>#${esc(f.id)} — ${esc(f.kind)}</h3>
    <p>${esc(f.message)}</p>
    <p class="note">Ferme ${fmt(f.producer_id)} · reçue ${fmt(f.created_at)}${f.due_at ? ` · limite ${fmt(f.due_at)}` : ''}
    ${f.proof_url ? ` · <a href="${esc(f.proof_url)}">lien joint</a>` : ''}</p>
    <form method="post" action="/admin/api/feedback/${esc(f.id)}/handle" class="inline-form">
      ${csrfField(token)}
      <label>État
        <select name="state">
          <option value="IN_REVIEW">En cours d’examen</option>
          <option value="ACCEPTED">Accepté</option>
          <option value="REFUSED">Refusé</option>
          <option value="SPAM">Spam</option>
          <option value="DUPLICATE">Doublon</option>
        </select>
      </label>
      <label>Raison <input name="reason" maxlength="1000"></label>
      <button class="btn" type="submit">Traiter</button>
    </form>
    ${f.kind === 'PROFILE_DELETION' && f.producer_id ? `
    <form method="post" action="/admin/api/producers/${esc(f.producer_id)}/erase" class="inline-form">
      ${csrfField(token)}
      <label>Raison de l’effacement <input name="reason" required maxlength="1000"></label>
      <label><input type="checkbox" name="confirm" required> Effacement définitif du profil</label>
      <button class="btn" type="submit">Effacer ce profil</button>
    </form>` : ''}
  </article>`).join('')}
<p class="note">Accepter une ré-évaluation fait passer une ferme refusée en candidate, pour une nouvelle étude.</p>

<h2 id="labels">Labels</h2>
${(labels ?? []).map((l) => `
  <article class="card">
    <h3>${esc(l.name)}</h3>
    <p class="note">Règle sur les céréales : <strong>${esc(l.grain_policy)}</strong> · approuvé le ${fmt(l.approved_by_admin_at)}
    ${l.spec_url ? ` · <a href="${esc(l.spec_url)}">cahier des charges</a>` : ''}</p>
    ${l.proof_excerpt ? `<blockquote lang="fr">« ${esc(l.proof_excerpt)} »</blockquote>` : '<p class="note">Aucun extrait de preuve.</p>'}
    <form method="post" action="/admin/api/labels/${esc(l.id)}/update">
      ${csrfField(token)}
      <label>Règle sur les céréales
        <select name="grain_policy">
          ${['STRICTLY_FORBIDDEN', 'TOLERATED_OR_ALLOWED', 'UNKNOWN'].map((v) => `<option value="${v}"${String(l.grain_policy) === v ? ' selected' : ''}>${v}</option>`).join('')}
        </select>
      </label>
      <label>Adresse du cahier des charges <input name="spec_url" value="${esc(l.spec_url ?? '')}" maxlength="2048"></label>
      <label>Extrait de preuve <textarea name="proof_excerpt" rows="3" maxlength="4000">${esc(l.proof_excerpt ?? '')}</textarea></label>
      <label>Résumé du cahier des charges <textarea name="spec_summary" rows="3" maxlength="4000">${esc(l.spec_summary ?? '')}</textarea></label>
      <button class="btn" type="submit">Enregistrer</button>
    </form>
    <form method="post" action="/admin/api/labels/${esc(l.id)}/approve" class="inline-form">
      ${csrfField(token)}<button class="btn btn-secondary" type="submit">Approuver ce label</button>
    </form>
  </article>`).join('') || '<p>Aucun label.</p>'}
<h3>Ajouter un label</h3>
<form method="post" action="/admin/api/labels">
  ${csrfField(token)}
  <label>Nom <input name="name" required maxlength="200"></label>
  <label>Règle sur les céréales
    <select name="grain_policy"><option>UNKNOWN</option><option value="STRICTLY_FORBIDDEN">STRICTLY_FORBIDDEN</option><option value="TOLERATED_OR_ALLOWED">TOLERATED_OR_ALLOWED</option></select>
  </label>
  <label>Adresse du cahier des charges <input name="spec_url" maxlength="2048"></label>
  <label>Extrait de preuve <textarea name="proof_excerpt" rows="3" maxlength="4000"></textarea></label>
  <button class="btn" type="submit">Ajouter</button>
</form>

<h2 id="sources">Sources</h2>
<div class="table-scroll"><table>
<thead><tr><th>Nom</th><th>Type</th><th>Adresse</th><th>Activée</th><th></th></tr></thead><tbody>
${(sources ?? []).map((s) => `<tr><td>${esc(s.name)}</td><td>${esc(s.kind)}</td>
  <td><a href="${esc(s.url)}">${esc(s.url)}</a></td><td>${s.enabled ? 'oui' : 'non'}</td>
  <td>
    <form method="post" action="/admin/api/sources/${esc(s.id)}/approve" class="inline-form">${csrfField(token)}<button class="btn btn-secondary" type="submit">Approuver</button></form>
    <form method="post" action="/admin/api/sources/${esc(s.id)}/disable" class="inline-form">${csrfField(token)}<button class="btn btn-secondary" type="submit">Désactiver</button></form>
  </td></tr>`).join('') || '<tr><td colspan="5">Aucune source.</td></tr>'}
</tbody></table></div>
<h3>Ajouter une source</h3>
<form method="post" action="/admin/api/sources">
  ${csrfField(token)}
  <label>Nom <input name="name" required maxlength="200"></label>
  <label>Adresse <input name="url" required maxlength="2048"></label>
  <label>Type
    <select name="kind"><option>DIRECTORY</option><option>LABEL</option><option>ASSOCIATION</option><option>OPEN_DATA</option><option>ALERT</option></select>
  </label>
  <label><input type="checkbox" name="enabled"> Activée immédiatement</label>
  <button class="btn" type="submit">Ajouter (inactive sauf case cochée)</button>
</form>

<h2>Repérage</h2>
<p>Collez un nom ou une adresse de ferme à explorer : rien n’est publié, la ferme rejoint la découverte.</p>
<form method="post" action="/admin/api/exploration">
  ${csrfField(token)}
  <label>Nom ou adresse <input name="text" maxlength="2000"></label>
  <label>Région NUTS 2 (si connue)
    <select name="nuts2_code"><option value="">—</option>
    ${(regions ?? []).map((r) => `<option value="${esc(r.nuts2_code)}">${esc(r.nuts2_code)} — ${esc(r.name)} (${esc(r.country_code)})</option>`).join('')}
    </select>
  </label>
  <label>Langue de recherche <input name="language" maxlength="10" placeholder="fr"></label>
  <label>Espèce
    <select name="species_code"><option value="">—</option><option>BOVIN</option><option>OVIN</option><option>CAPRIN</option><option>AUTRE_HERBIVORE</option></select>
  </label>
  <button class="btn" type="submit">Ajouter au repérage</button>
</form>

<h2 id="robots">Robots</h2>
<div class="table-scroll"><table>
<thead><tr><th>Robot</th><th>Pause</th><th>Dernier passage</th><th>Dernier succès</th><th>Actions</th></tr></thead><tbody>
${(robots ?? []).map((r) => `<tr><td>${esc(r.robot)}</td><td>${r.paused ? `oui — ${esc(r.pause_reason ?? '')}` : 'non'}</td>
  <td>${fmt(r.last_run_at)}</td><td>${fmt(r.last_success_at)}</td>
  <td>
    <form method="post" action="/admin/api/robots/${esc(r.robot)}/pause" class="inline-form">${csrfField(token)}
      <label>Raison <input name="reason" required maxlength="500"></label>
      <button class="btn btn-secondary" type="submit">Pause</button></form>
    <form method="post" action="/admin/api/robots/${esc(r.robot)}/resume" class="inline-form">${csrfField(token)}
      <button class="btn btn-secondary" type="submit">Reprise</button></form>
    <form method="post" action="/admin/api/robots/${esc(r.robot)}/run" class="inline-form">${csrfField(token)}
      <input type="hidden" name="workflow" value="${esc(WORKFLOW_BY_ROBOT[String(r.robot)] ?? '')}">
      <button class="btn" type="submit">Lancer</button></form>
  </td></tr>`).join('') || '<tr><td colspan="5">Aucun robot.</td></tr>'}
</tbody></table></div>
<form method="post" action="/admin/api/robots/EMAILS/run" class="inline-form">
  ${csrfField(token)}
  <label>Lancer un workflow précis <select name="workflow">${workflowOptions}</select></label>
  <button class="btn" type="submit">Lancer</button>
</form>

<h2 id="quotas">Quotas</h2>
<p>Les plafonds ne sont jamais relevés ici (disjoncteur à 80 %). On peut seulement lever un blocage.</p>
<div class="table-scroll"><table>
<thead><tr><th>Service</th><th>Mesure</th><th>Période</th><th>Utilisé</th><th>Plafond interne</th><th>%</th><th>Bloqué jusqu’au</th><th></th></tr></thead><tbody>
${(quotas ?? []).map((q) => `<tr><td>${esc(q.service)}</td><td>${esc(q.metric)}</td><td>${esc(q.period)}</td>
  <td>${fmt(q.used)}</td><td>${fmt(q.internal_cap)}</td><td>${q.pct === null || q.pct === undefined ? 'non précisé' : `${esc(q.pct)} %`}</td>
  <td>${fmt(q.blocked_until)}</td>
  <td>${q.period_start ? `<form method="post" action="/admin/api/quotas/reset" class="inline-form">${csrfField(token)}
    <input type="hidden" name="service" value="${esc(q.service)}"><input type="hidden" name="metric" value="${esc(q.metric)}">
    <input type="hidden" name="period" value="${esc(q.period)}"><input type="hidden" name="period_start" value="${esc(q.period_start)}">
    <button class="btn btn-secondary" type="submit">Lever le blocage</button></form>` : ''}</td></tr>`).join('') || '<tr><td colspan="8">Aucun quota.</td></tr>'}
</tbody></table></div>

<section class="band-soft">
<h2 id="map">Carte d’administration — toutes les fermes par statut</h2>
<p><span class="st st-candidate">○ candidate</span> · <span class="st st-pending">▲ en attente d’e-mail</span> ·
<span class="st st-published">● publiée</span> · <span class="st st-rejected">✕ refusée</span> ·
<span class="st st-suspended">■ suspendue</span></p>
<div class="table-scroll"><table>
<thead><tr><th>#</th><th>Ferme</th><th>Statut</th><th>Commune</th><th>Latitude</th><th>Longitude</th><th>Déplacer le marqueur</th></tr></thead><tbody>
${(mapRows ?? []).map((p) => `<tr><td>${esc(p.id)}</td><td>${esc(p.farm_name)}<br><span class="note">${esc(p.slug)}</span></td>
  <td>${statusBadge(p.status)}</td><td>${fmt(p.commune)}</td>
  <td>${p.lat === null || p.lat === undefined ? 'non précisé' : esc(p.lat)}</td>
  <td>${p.lng === null || p.lng === undefined ? 'non précisé' : esc(p.lng)}</td>
  <td><form method="post" action="/admin/api/producers/${esc(p.id)}/location" class="inline-form">${csrfField(token)}
    <label>Lat. <input name="lat" required inputmode="decimal" value="${esc(p.lat ?? '')}" size="10"></label>
    <label>Long. <input name="lng" required inputmode="decimal" value="${esc(p.lng ?? '')}" size="10"></label>
    <button class="btn btn-secondary" type="submit">Placer</button></form></td></tr>`).join('') || '<tr><td colspan="7">Aucune ferme.</td></tr>'}
</tbody></table></div>
<p class="note">Liste limitée aux 300 premières fermes. Un déplacement est noté au journal avec l’auteur « administrateur ».</p>
</section>

<h2 id="settings">Interrupteurs</h2>
${switchForm('auto_publish_enabled', 'Publication automatique')}
${switchForm('email_sending_enabled', 'Envoi d’e-mails')}
<p class="note">Au démarrage, les deux valent <code>false</code>. Tout changement demande une confirmation explicite.</p>

<h2>Publication du site</h2>
<form method="post" action="/admin/api/publish" class="inline-form">
  ${csrfField(token)}
  <input type="hidden" name="workflow" value="06_publish.yml">
  <button class="btn" type="submit">Fabriquer et publier le site</button>
</form>

<h2 id="journal">Journal d’une ferme</h2>
<form method="get" action="/admin" class="inline-form">
  <label>Identifiant de la ferme <input name="producer_id" required inputmode="numeric" value="${esc(journalId)}"></label>
  <button class="btn btn-secondary" type="submit">Voir le journal</button>
</form>
${journalHtml}
</div>
</main>
<footer><div class="wrap"><p class="note">EU Grass Producers — administration. Seule la fiche publiée est publique.</p></div></footer>
</body>
</html>`;

  return htmlResponse(html);
}
