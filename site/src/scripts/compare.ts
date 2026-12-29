import { readCompare, writeCompare } from './compare-toggle';

interface Cfg { lang: string; strings: Record<string, string>; codes: Record<string, Record<string, string>>; countries: Record<string, string> }

function el<K extends keyof HTMLElementTagNameMap>(tag: K, text?: string): HTMLElementTagNameMap[K] {
  const n = document.createElement(tag);
  if (text != null) n.textContent = text;
  return n;
}

interface Lite {
  slug: string; farm_name: string; country_code: string; region_name: string | null; commune: string | null;
  species: string[]; breeds: string[]; products: string[]; diet_details: string | null; grazing_practices: string | null;
  farming_modes: string[]; finishing_protocol: string | null; label_names: string[]; validation_mode: string | null;
  last_verified_at: string | null; last_written_confirmation_at: string | null; direct_sale: string; online_order: string;
  delivery: string; farm_stay: string;
}

export async function initCompare(): Promise<void> {
  const wrap = document.querySelector('#compare-root') as HTMLElement | null;
  const cfgEl = document.querySelector('#compare-config') as HTMLElement | null;
  if (!wrap || !cfgEl) return;
  let cfg: Cfg;
  try { cfg = JSON.parse(cfgEl.dataset.config ?? '{}'); } catch { return; }
  const S = cfg.strings;
  const params = new URLSearchParams(location.search);
  let ids = (params.get('ids') ?? '').split(',').map((s) => s.trim()).filter(Boolean);
  if (!ids.length) ids = readCompare();
  ids = ids.slice(0, 4);

  let rows: Lite[] = [];
  try {
    const r = await fetch('/data/compare.json', { headers: { Accept: 'application/json' } });
    rows = r.ok ? await r.json() : [];
  } catch { rows = []; }
  const bySlug = new Map((Array.isArray(rows) ? rows : []).map((r) => [r.slug, r]));
  const removed = ids.filter((id) => !bySlug.has(id));
  const selected = ids.map((id) => bySlug.get(id)).filter(Boolean) as Lite[];
  if (removed.length) {
    const note = el('p', S.removedNotice);
    note.setAttribute('role', 'status');
    wrap.prepend(note);
  }
  if (ids.length) writeCompare(selected.map((r) => r.slug));

  const empty = document.querySelector('#compare-empty') as HTMLElement | null;
  const tableWrap = document.querySelector('#compare-table-wrap') as HTMLElement | null;
  if (selected.length < 2) {
    if (empty) empty.hidden = false;
    if (tableWrap) tableWrap.hidden = true;
    return;
  }
  if (empty) empty.hidden = true;
  if (tableWrap) tableWrap.hidden = false;

  const code = (fam: string, v: string) => cfg.codes[fam]?.[v] ?? v;
  const tri = (v: string) => v === 'YES' ? S.yes : v === 'NO' ? S.no : S.notSpecified;
  const join = (arr: string[], fam: string) => arr?.length ? arr.map((v) => code(fam, v)).join(', ') : S.notSpecified;
  const fmtDate = (iso: string | null) => iso ? new Intl.DateTimeFormat(cfg.lang, { year: 'numeric', month: 'long', day: 'numeric' }).format(new Date(iso)) : S.notSpecified;

  const rowDefs: { label: string; value: (r: Lite) => string }[] = [
    { label: S.rowCountryRegion, value: (r) => [cfg.countries[r.country_code] ?? r.country_code, r.region_name, r.commune].filter(Boolean).join(' · ') || S.notSpecified },
    { label: S.rowSpecies, value: (r) => join(r.species, 'species') },
    { label: S.rowBreeds, value: (r) => r.breeds?.length ? r.breeds.join(', ') : S.notSpecified },
    { label: S.rowProducts, value: (r) => join(r.products, 'products') },
    { label: S.rowDiet, value: (r) => r.diet_details || S.notSpecified },
    { label: S.rowGrazing, value: (r) => r.grazing_practices || S.notSpecified },
    { label: S.rowModes, value: (r) => join(r.farming_modes, 'farming_modes') },
    { label: S.rowFinishing, value: (r) => r.finishing_protocol || S.notSpecified },
    { label: S.rowLabels, value: (r) => r.label_names?.length ? r.label_names.join(', ') : S.notSpecified },
    { label: S.rowValidation, value: (r) => r.validation_mode ? code('validation_mode', r.validation_mode) : S.notSpecified },
    { label: S.rowDates, value: (r) => `${fmtDate(r.last_verified_at)} / ${fmtDate(r.last_written_confirmation_at)}` },
    { label: S.rowDirect, value: (r) => tri(r.direct_sale) },
    { label: S.rowOnline, value: (r) => tri(r.online_order) },
    { label: S.rowDelivery, value: (r) => tri(r.delivery) },
    { label: S.rowStay, value: (r) => tri(r.farm_stay) },
  ];

  const diffOnly = document.querySelector<HTMLInputElement>('#diff-only');
  const table = el('table');
  const render = () => {
    table.textContent = '';
    const thead = el('thead');
    const hrow = el('tr');
    hrow.appendChild(el('th'));
    for (const r of selected) {
      const th = el('th');
      const a = el('a', r.farm_name);
      a.href = `/${cfg.lang}/producers/${r.slug}/`;
      th.appendChild(a);
      hrow.appendChild(th);
    }
    thead.appendChild(hrow);
    table.appendChild(thead);
    const tbody = el('tbody');
    for (const row of rowDefs) {
      const vals = selected.map(row.value);
      if (diffOnly?.checked && new Set(vals).size <= 1) continue;
      const tr = el('tr');
      const th = el('th'); th.scope = 'row'; th.textContent = row.label;
      tr.appendChild(th);
      for (const v of vals) tr.appendChild(el('td', v));
      tbody.appendChild(tr);
    }
    table.appendChild(tbody);
  };
  render();
  diffOnly?.addEventListener('change', render);
  if (tableWrap) { tableWrap.textContent = ''; tableWrap.appendChild(table); }
}
