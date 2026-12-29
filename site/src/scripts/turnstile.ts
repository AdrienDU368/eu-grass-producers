let loading = false;

/** Turnstile est chargé seulement quand le visiteur commence le formulaire (interaction). */
export function ensureTurnstile(): void {
  if (loading || (window as any).turnstile) return;
  loading = true;
  const s = document.createElement('script');
  s.src = 'https://challenges.cloudflare.com/turnstile/v0/api.js';
  s.async = true;
  s.defer = true;
  document.head.appendChild(s);
}
export function initTurnstileOnInteraction(form: HTMLFormElement): void {
  const start = () => ensureTurnstile();
  form.addEventListener('focusin', start, { once: true });
  form.addEventListener('input', start, { once: true });
  form.addEventListener('pointerdown', start, { once: true });
}
export function turnstileToken(form: HTMLFormElement): string {
  const el = form.querySelector<HTMLInputElement>('input[name="cf-turnstile-response"]');
  return el?.value ?? '';
}
