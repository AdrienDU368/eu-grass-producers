const KEY = 'egp-compare';

export function readCompare(): string[] {
  try {
    const v = JSON.parse(localStorage.getItem(KEY) ?? '[]');
    return Array.isArray(v) ? v.filter((x) => typeof x === 'string').slice(0, 4) : [];
  } catch {
    return [];
  }
}
export function writeCompare(slugs: string[]): void {
  try { localStorage.setItem(KEY, JSON.stringify(slugs.slice(0, 4))); } catch { /* stockage indisponible */ }
}
export function toggleCompare(slug: string): string[] {
  const cur = readCompare();
  const next = cur.includes(slug) ? cur.filter((s) => s !== slug) : [...cur, slug].slice(0, 4);
  writeCompare(next);
  return next;
}
export function syncCompareButtons(): void {
  const sel = readCompare();
  document.querySelectorAll<HTMLButtonElement>('[data-compare]').forEach((b) => {
    b.setAttribute('aria-pressed', sel.includes(b.dataset.compare ?? '') ? 'true' : 'false');
  });
}
export function initCompareToggle(onChange?: (sel: string[]) => void): void {
  document.addEventListener('click', (e) => {
    const b = (e.target as HTMLElement)?.closest?.('[data-compare]') as HTMLButtonElement | null;
    if (!b?.dataset.compare) return;
    const next = toggleCompare(b.dataset.compare);
    syncCompareButtons();
    onChange?.(next);
  });
  syncCompareButtons();
}
export function compareUrl(lang: string, slugs: string[]): string {
  return `/${lang}/compare/${slugs.length ? `?ids=${slugs.join(',')}` : ''}`;
}
