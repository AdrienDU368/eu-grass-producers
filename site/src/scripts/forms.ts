import { ensureTurnstile, initTurnstileOnInteraction, turnstileToken } from './turnstile';

function setStatus(form: HTMLFormElement, text: string, isError: boolean): void {
  const status = form.querySelector('#form-status');
  if (status) {
    status.textContent = text;
    status.setAttribute('role', isError ? 'alert' : 'status');
    status.classList.toggle('error', isError);
  }
}

async function postJson(url: string, body: Record<string, unknown>): Promise<boolean> {
  try {
    const r = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    return r.ok;
  } catch {
    return false;
  }
}
function field(form: HTMLFormElement, name: string): string {
  const el = form.querySelector<HTMLInputElement | HTMLTextAreaElement | HTMLSelectElement>(`[name="${name}"]`);
  return (el?.value ?? '').trim();
}

export function initFeedbackForm(): void {
  const form = document.querySelector<HTMLFormElement>('#feedback-form');
  if (!form) return;
  initTurnstileOnInteraction(form);
  const thanks = form.dataset.thanks ?? '';
  const errorText = form.dataset.error ?? '';
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    ensureTurnstile();
    form.querySelectorAll('input, textarea, select, button').forEach((n) => { (n as HTMLButtonElement).disabled = true; });
    const ok = await postJson('/api/feedback', {
      kind: field(form, 'kind'),
      slug: field(form, 'slug') || undefined,
      farm_name: field(form, 'farm_name') || undefined,
      message: field(form, 'message'),
      contact: field(form, 'contact') || undefined,
      website: field(form, 'website'),
      turnstile_token: turnstileToken(form) || undefined,
    });
    form.reset();
    form.querySelectorAll('input, textarea, select, button').forEach((n) => { (n as HTMLButtonElement).disabled = false; });
    setStatus(form, ok ? thanks : errorText, !ok);
  });
}

export function initReevaluationForm(): void {
  const form = document.querySelector<HTMLFormElement>('#reevaluation-form');
  if (!form) return;
  initTurnstileOnInteraction(form);
  const thanks = form.dataset.thanks ?? '';
  const errorText = form.dataset.error ?? form.dataset.thanks ?? '';
  const honorError = form.dataset.honorError ?? '';
  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    ensureTurnstile();
    const honor = form.querySelector<HTMLInputElement>('#honor');
    if (!honor?.checked) { setStatus(form, honorError, true); honor?.focus(); return; }
    form.querySelectorAll('input, textarea, select, button').forEach((n) => { (n as HTMLButtonElement).disabled = true; });
    const ok = await postJson('/api/feedback', {
      kind: 'REEVALUATION',
      slug: field(form, 'slug') || undefined,
      farm_name: field(form, 'farm_name') || undefined,
      message: field(form, 'message'),
      contact: field(form, 'contact') || undefined,
      honor_statement: true,
      website: field(form, 'website'),
      turnstile_token: turnstileToken(form) || undefined,
    });
    form.reset();
    form.querySelectorAll('input, textarea, select, button').forEach((n) => { (n as HTMLButtonElement).disabled = false; });
    setStatus(form, ok ? thanks : errorText, !ok);
  });
}

export function initFarmerUpdate(): void {
  const form = document.querySelector<HTMLFormElement>('#farmer-update-form');
  const reqForm = document.querySelector<HTMLFormElement>('#magic-request-form');
  // Le token est lu après # : jamais dans l'URL envoyée au serveur.
  const token = location.hash ? location.hash.slice(1) : '';
  const tokenInput = document.querySelector<HTMLInputElement>('#token-value');
  if (tokenInput) tokenInput.value = token;
  const noToken = document.querySelector('#no-token-note');
  if (noToken) (noToken as HTMLElement).hidden = !!token;
  if (reqForm) {
    initTurnstileOnInteraction(reqForm);
    reqForm.addEventListener('submit', async (e) => {
      e.preventDefault();
      ensureTurnstile();
      const ok = await postJson('/api/magic/request', {
        slug: field(reqForm, 'slug'),
        email: field(reqForm, 'email'),
        website: field(reqForm, 'website'),
        turnstile_token: turnstileToken(reqForm) || undefined,
      });
      const status = reqForm.querySelector('#request-status');
      if (status) status.textContent = reqForm.dataset.sent ?? '';
      void ok;
      reqForm.reset();
    });
  }
  if (form) {
    initTurnstileOnInteraction(form);
    form.addEventListener('submit', async (e) => {
      e.preventDefault();
      ensureTurnstile();
      const ok = await postJson('/api/magic/submit', {
        slug: field(form, 'slug'),
        token,
        commune: field(form, 'commune') || undefined,
        phone: field(form, 'phone') || undefined,
        email: field(form, 'email') || undefined,
        website_url: field(form, 'website_url') || undefined,
        turnstile_token: turnstileToken(form) || undefined,
      });
      setStatus(form, ok ? (form.dataset.sent ?? '') : (form.dataset.error ?? ''), !ok);
      if (ok) form.reset();
    });
  }
}
