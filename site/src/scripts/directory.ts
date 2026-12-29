import { applyFilters, containsContact, emptyFilters, filtersToParams, paramsToFilters, type FilterState } from '../lib/filters';
import { circlePolygon, withDistance, type LatLng } from '../lib/distance';
import { daysSince, isStale } from '../lib/freshness';
import { initCompareToggle, readCompare } from './compare-toggle';
import type { PublicProducer } from '../types/producer';

interface DirConfig {
  lang: string;
  tc: (path: string, vars?: Record<string, string | number>) => string;
  strings: Record<string, string>;
  codes: Record<string, Record<string, string>>;
  countries: Record<string, string>;
  mapStyleUrl: string;
}

const $ = <T extends HTMLElement = HTMLElement>(sel: string) => document.querySelector(sel) as T | null;
function el<K extends keyof HTMLElementTagNameMap>(tag: K, cls?: string, text?: string): HTMLElementTagNameMap[K] {
  const n = document.createElement(tag);
  if (cls) n.className = cls;
  if (text != null) n.textContent = text;
  return n;
}

export function initDirectory(): void {
  const cfgEl = $('#dir-config');
  if (!cfgEl) return;
  let cfg: DirConfig;
  try { cfg = JSON.parse(cfgEl.dataset.config ?? '{}'); } catch { return; }
  const S = cfg.strings;
  const codeLabel = (fam: string, code: string) => cfg.codes[fam]?.[code] ?? code;
  const validationClass = (m: string | null) => m === 'EXPLICIT_WEB_PROOF' ? 'proof proof-web' : m === 'EMAIL_CONFIRMED' ? 'proof proof-email' : m === 'STRICT_LABEL_CERTIFIED' ? 'proof proof-label' : 'proof';
  const freshText = (iso: string | null) => {
    if (!iso) return S.notSpecified;
    const days = daysSince(iso);
    if (days == null) return S.notSpecified;
    if (days === 0) return S.verifiedToday;
    if (days === 1) return S.verifiedYesterday;
    return (S.verifiedTpl ?? '').split('{days}').join(String(days));
  };

  let all: PublicProducer[] | null = null;
  let dataPromise: Promise<PublicProducer[]> | null = null;
  let current: (PublicProducer & { distanceKm?: number })[] = [];
  let page = 1;
  const PAGE_SIZE = 24;
  let nearCenter: LatLng | null = null;
  let nearRadius = 50;
  let picking = false;
  let loggedFor = '';

  const form = $<HTMLFormElement>('#filters-form');
  const listEl = $<HTMLUListElement>('#producer-list');
  const countEl = $('#results-count');
  const chipsEl = $<HTMLUListElement>('#chips');
  const emptyEl = $('#no-results');
  const pagEl = $('#pagination');
  const trayEl = $('#compare-tray');
  const trayLink = $<HTMLAnchorElement>('#compare-link');
  const mapBox = $('#map-box');
  const listBox = $('#list-box');
  if (!form || !listEl) return;

  function loadData(): Promise<PublicProducer[]> {
    if (all) return Promise.resolve(all);
    if (!dataPromise) {
      dataPromise = fetch('/data/producers.json', { headers: { Accept: 'application/json' } })
        .then((r) => (r.ok ? r.json() : []))
        .then((rows) => { all = Array.isArray(rows) ? rows : []; return all; })
        .catch(() => { all = []; return all; });
    }
    return dataPromise;
  }

  function checkedValues(name: string): string[] {
    return [...form!.querySelectorAll<HTMLInputElement>(`input[name="${name}"]:checked`)].map((i) => i.value);
  }
  function collect(): FilterState {
    const f = emptyFilters();
    f.q = ($<HTMLInputElement>('#f-q')?.value ?? '').trim();
    f.country = $<HTMLSelectElement>('#f-country')?.value ?? '';
    f.region = $<HTMLSelectElement>('#f-region')?.value ?? '';
    f.species = checkedValues('species');
    f.product = checkedValues('product');
    f.mode = checkedValues('mode');
    f.validation = checkedValues('validation');
    f.direct = form!.querySelector<HTMLInputElement>('input[name="direct"]')?.checked ?? false;
    f.online = form!.querySelector<HTMLInputElement>('input[name="online"]')?.checked ?? false;
    f.delivery = form!.querySelector<HTMLInputElement>('input[name="delivery"]')?.checked ?? false;
    f.stay = form!.querySelector<HTMLInputElement>('input[name="stay"]')?.checked ?? false;
    f.stayTypes = checkedValues('stayType');
    return f;
  }
  function applyToForm(f: FilterState): void {
    const q = $<HTMLInputElement>('#f-q'); if (q) q.value = f.q;
    const c = $<HTMLSelectElement>('#f-country'); if (c) c.value = f.country;
    updateRegionOptions(f.country);
    const r = $<HTMLSelectElement>('#f-region'); if (r) r.value = f.region;
    const setGroup = (name: string, vals: string[]) => form!.querySelectorAll<HTMLInputElement>(`input[name="${name}"]`).forEach((i) => { i.checked = vals.includes(i.value); });
    setGroup('species', f.species); setGroup('product', f.product); setGroup('mode', f.mode);
    setGroup('validation', f.validation); setGroup('stayType', f.stayTypes);
    const setOne = (name: string, on: boolean) => { const i = form!.querySelector<HTMLInputElement>(`input[name="${name}"]`); if (i) i.checked = on; };
    setOne('direct', f.direct); setOne('online', f.online); setOne('delivery', f.delivery); setOne('stay', f.stay);
    renderChips(f);
  }
  function updateRegionOptions(country: string): void {
    const sel = $<HTMLSelectElement>('#f-region');
    if (!sel) return;
    sel.querySelectorAll('optgroup').forEach((g) => { (g as HTMLOptGroupElement).hidden = !!country && g.dataset.country !== country; });
  }

  function chipItems(f: FilterState): { key: string; label: string }[] {
    const out: { key: string; label: string }[] = [];
    if (f.q) out.push({ key: 'q', label: f.q });
    if (f.country) out.push({ key: 'country', label: cfg.countries[f.country] ?? f.country });
    if (f.region) out.push({ key: 'region', label: f.region });
    f.species.forEach((v) => out.push({ key: `species:${v}`, label: codeLabel('species', v) }));
    f.product.forEach((v) => out.push({ key: `product:${v}`, label: codeLabel('products', v) }));
    f.mode.forEach((v) => out.push({ key: `mode:${v}`, label: codeLabel('farming_modes', v) }));
    f.validation.forEach((v) => out.push({ key: `validation:${v}`, label: codeLabel('validation_mode', v) }));
    if (f.direct) out.push({ key: 'direct', label: S.directLabel });
    if (f.online) out.push({ key: 'online', label: S.onlineLabel });
    if (f.delivery) out.push({ key: 'delivery', label: S.deliveryLabel });
    if (f.stay) out.push({ key: 'stay', label: S.stayLabel });
    f.stayTypes.forEach((v) => out.push({ key: `stayType:${v}`, label: codeLabel('farm_stay_types', v) }));
    return out;
  }
  function renderChips(f: FilterState): void {
    if (!chipsEl) return;
    chipsEl.textContent = '';
    for (const chip of chipItems(f)) {
      const li = el('li', 'chip');
      li.appendChild(el('span', undefined, chip.label));
      const btn = el('button', undefined, '×');
      btn.type = 'button';
      btn.setAttribute('aria-label', (S.removeFilterTpl ?? 'Retirer {label}').split('{label}').join(chip.label));
      btn.dataset.remove = chip.key;
      li.appendChild(btn);
      chipsEl.appendChild(li);
    }
  }
  function removeChip(key: string): void {
    const f = collect();
    const [fam, val] = key.split(':');
    const uncheck = (name: string, value?: string) => form!.querySelectorAll<HTMLInputElement>(`input[name="${name}"]`).forEach((i) => { if (!value || i.value === value) i.checked = false; });
    switch (key) {
      case 'q': { const q = $<HTMLInputElement>('#f-q'); if (q) q.value = ''; break; }
      case 'country': { const c = $<HTMLSelectElement>('#f-country'); if (c) c.value = ''; const r = $<HTMLSelectElement>('#f-region'); if (r) r.value = ''; updateRegionOptions(''); break; }
      case 'region': { const r = $<HTMLSelectElement>('#f-region'); if (r) r.value = ''; break; }
      case 'direct': case 'online': case 'delivery': case 'stay': uncheck(key); break;
      default:
        if (fam === 'species') uncheck('species', val);
        else if (fam === 'product') uncheck('product', val);
        else if (fam === 'mode') uncheck('mode', val);
        else if (fam === 'validation') uncheck('validation', val);
        else if (fam === 'stayType') uncheck('stayType', val);
    }
    void refresh(true);
    void f;
  }

  function card(p: PublicProducer & { distanceKm?: number }): HTMLLIElement {
    const li = el('li', 'card');
    const h = el('h3');
    const a = el('a', undefined, p.farm_name);
    a.href = `/${cfg.lang}/producers/${p.slug}/`;
    h.appendChild(a);
    li.appendChild(h);
    const meta = [p.commune, p.region_name, cfg.countries[p.country_code] ?? p.country_code].filter(Boolean).join(' · ');
    li.appendChild(el('p', 'meta', meta));
    const tags = [...new Set([...(p.species ?? []).map((c) => codeLabel('species', c)), ...(p.products ?? []).map((c) => codeLabel('products', c))])];
    li.appendChild(el('p', undefined, tags.join(' · ') || S.notSpecified));
    if (p.validation_mode) li.appendChild(el('p', undefined)).appendChild(el('span', validationClass(p.validation_mode), codeLabel('validation_mode', p.validation_mode)));
    if (p.last_verified_at) {
      const fp = el('p', 'note');
      fp.appendChild(el('span', undefined, freshText(p.last_verified_at)));
      if (isStale(p.last_verified_at)) fp.appendChild(el('span', 'stale', ` ${S.stale}`));
      li.appendChild(fp);
    }
    if (typeof p.distanceKm === 'number') li.appendChild(el('p', 'note', (S.distanceTpl ?? '').split('{km}').join(String(Math.round(p.distanceKm)))));
    if (p.lat == null) li.appendChild(el('p', 'note', S.noGpsNote));
    const acts = el('p', 'actions');
    const view = el('a', 'btn btn-secondary', (S.viewFarmTpl ?? '').split('{name}').join(p.farm_name));
    view.href = `/${cfg.lang}/producers/${p.slug}/`;
    acts.appendChild(view);
    const cmp = el('button', 'btn btn-secondary', S.compare);
    cmp.type = 'button';
    cmp.dataset.compare = p.slug;
    cmp.setAttribute('aria-pressed', readCompare().includes(p.slug) ? 'true' : 'false');
    acts.appendChild(cmp);
    li.appendChild(acts);
    return li;
  }

  async function refresh(resetPage: boolean): Promise<void> {
    if (resetPage) page = 1;
    const f = collect();
    renderChips(f);
    const params = filtersToParams(f);
    const qs = params.toString();
    history.replaceState(null, '', qs ? `${location.pathname}?${qs}` : location.pathname);
    await loadData();
    let rows = applyFilters(all ?? [], f);
    if (nearCenter) {
      const near = withDistance(rows, nearCenter).filter((r) => r.distanceKm <= nearRadius);
      current = near as (PublicProducer & { distanceKm?: number })[];
    } else {
      rows = [...rows].sort((x, y) => String(y.last_verified_at ?? '').localeCompare(String(x.last_verified_at ?? '')) || x.farm_name.localeCompare(y.farm_name));
      current = rows;
    }
    render();
    updateMapData();
    maybeLogZero(f);
  }

  function maybeLogZero(f: FilterState): void {
    if (current.length > 0) return;
    const sig = filtersToParams(f).toString();
    if (!sig || loggedFor === sig) return;
    loggedFor = sig;
    if (containsContact(f.q)) return;
    const body: Record<string, string> = {};
    const p = filtersToParams(f);
    p.forEach((v, k) => { body[k] = v; });
    try {
      fetch('/api/search-log', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body), keepalive: true }).catch(() => {});
    } catch { /* anonyme, best effort */ }
  }

  function render(): void {
    if (countEl) countEl.textContent = (S.resultsTpl ?? '').split('{count}').join(String(current.length));
    const totalPages = Math.max(1, Math.ceil(current.length / PAGE_SIZE));
    if (page > totalPages) page = totalPages;
    const slice = current.slice((page - 1) * PAGE_SIZE, page * PAGE_SIZE);
    listEl!.textContent = '';
    for (const p of slice) listEl!.appendChild(card(p));
    if (emptyEl) emptyEl.hidden = current.length > 0;
    if (pagEl) {
      pagEl.textContent = '';
      if (totalPages > 1) {
        const mkBtn = (label: string, target: number, disabled: boolean, currentPage = false) => {
          const b = el('button', undefined, label);
          b.type = 'button';
          b.disabled = disabled;
          if (currentPage) b.setAttribute('aria-current', 'page');
          b.addEventListener('click', () => { page = target; render(); listEl!.scrollIntoView?.({ block: 'start' }); });
          return b;
        };
        pagEl.appendChild(mkBtn(S.previous, page - 1, page <= 1));
        for (let i = 1; i <= totalPages; i++) {
          if (totalPages > 9 && Math.abs(i - page) > 2 && i !== 1 && i !== totalPages) continue;
          pagEl.appendChild(mkBtn((S.pageTpl ?? 'Page {page}').split('{page}').join(String(i)), i, false, i === page));
        }
        pagEl.appendChild(mkBtn(S.next, page + 1, page >= totalPages));
      }
    }
    nearStatusIfNeeded();
  }

  function nearStatusIfNeeded(): void {
    const status = $('#nearme-status');
    if (!status || !nearCenter) return;
    if (current.length > 0) { status.textContent = ''; return; }
    const f = collect();
    const rows = applyFilters(all ?? [], f);
    const sorted = withDistance(rows, nearCenter);
    const nearest = sorted[0];
    const parts: string[] = [];
    if (nearest) parts.push((S.nearestTpl ?? '').split('{name}').join(nearest.farm_name).split('{km}').join(String(Math.round(nearest.distanceKm))));
    parts.push(S.tryLarger);
    status.textContent = parts.join(' ');
    const btn = $<HTMLButtonElement>('#try-larger');
    if (btn) btn.hidden = !(nearRadius < 100);
  }

  // ---------- Carte (chargée seulement ici, après le texte / au clic) ----------
  let map: any = null;
  let mapLoading = false;
  function features(rows: (PublicProducer & { distanceKm?: number })[]): { type: 'FeatureCollection'; features: Record<string, unknown>[] } {
    return {
      type: 'FeatureCollection',
      features: rows.filter((p) => p.lat != null && p.lng != null).map((p) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [p.lng as number, p.lat as number] },
        properties: {
          slug: p.slug, name: p.farm_name, commune: p.commune ?? '', country: cfg.countries[p.country_code] ?? p.country_code,
          species: (p.species ?? []).map((c) => codeLabel('species', c)).join(' · '),
          products: (p.products ?? []).map((c) => codeLabel('products', c)).join(' · '),
          validation_mode: p.validation_mode ?? '', stale: isStale(p.last_verified_at) ? 'yes' : 'no',
          verified: freshText(p.last_verified_at), url: `/${cfg.lang}/producers/${p.slug}/`,
        },
      })),
    };
  }
  function drawIcon(maplibre: any, color: string, shape: string, stale: boolean): string {
    const size = stale ? 36 : 28;
    const c = document.createElement('canvas');
    c.width = size; c.height = size;
    const ctx = c.getContext('2d')!;
    const cx = size / 2, cy = size / 2, r = 8;
    ctx.fillStyle = color;
    ctx.beginPath();
    if (shape === 'circle') ctx.arc(cx, cy, r, 0, Math.PI * 2);
    else if (shape === 'square') ctx.rect(cx - r, cy - r, r * 2, r * 2);
    else { ctx.moveTo(cx, cy - r - 1); ctx.lineTo(cx + r + 1, cy); ctx.lineTo(cx, cy + r + 1); ctx.lineTo(cx - r - 1, cy); ctx.closePath(); }
    ctx.fill();
    ctx.lineWidth = 2; ctx.strokeStyle = '#ffffff'; ctx.stroke();
    if (stale) { ctx.beginPath(); ctx.arc(cx, cy, r + 4, 0, Math.PI * 2); ctx.strokeStyle = '#8a5300'; ctx.lineWidth = 3; ctx.stroke(); }
    const id = `pin-${color.replace('#', '')}-${shape}-${stale ? 's' : 'f'}`;
    if (!map.hasImage(id)) map.addImage(id, { width: size, height: size, data: ctx.getImageData(0, 0, size, size).data });
    void maplibre;
    return id;
  }
  async function initMap(): Promise<void> {
    if (map) { map.resize?.(); return; }
    if (mapLoading) return;
    mapLoading = true;
    const container = $('#map');
    if (!container) return;
    await loadData();
    try {
      const maplibregl = await import('maplibre-gl');
      map = new maplibregl.Map({
        container,
        style: cfg.mapStyleUrl,
        center: [10, 48],
        zoom: 3,
        attributionControl: false,
      });
      let styleOk = false;
      const fail = () => {
        const fb = $('#map-fallback');
        if (fb) fb.hidden = false;
        if (window.innerWidth < 1000) showView('list');
      };
      map.on('error', () => { if (!styleOk) fail(); });
      const timer = window.setTimeout(() => { if (!styleOk) fail(); }, 10000);
      map.on('load', () => {
        styleOk = true;
        window.clearTimeout(timer);
        const fb = $('#map-fallback');
        if (fb) fb.hidden = true;
        map.addSource('farms', { type: 'geojson', data: features(current.length ? current : (all ?? [])), cluster: true, clusterRadius: 50, clusterMaxZoom: 12 });
        map.addLayer({ id: 'clusters', type: 'circle', source: 'farms', filter: ['has', 'point_count'], paint: { 'circle-color': '#312d2a', 'circle-radius': 20 } });
        map.addLayer({ id: 'cluster-count', type: 'symbol', source: 'farms', filter: ['has', 'point_count'], layout: { 'text-field': ['get', 'point_count_abbreviated'], 'text-size': 13 }, paint: { 'text-color': '#ffffff' } });
        const modes: [string, string, string][] = [
          ['EXPLICIT_WEB_PROOF', '#33553c', 'circle'],
          ['EMAIL_CONFIRMED', '#006b8f', 'square'],
          ['STRICT_LABEL_CERTIFIED', '#6b4a8f', 'diamond'],
        ];
        for (const [mode, color, shape] of modes) {
          for (const stale of [false, true]) {
            const icon = drawIcon(maplibregl, color, shape, stale);
            map.addLayer({
              id: `pins-${mode}-${stale ? 's' : 'f'}`, type: 'symbol', source: 'farms',
              filter: ['all', ['!', ['has', 'point_count']], ['==', ['get', 'validation_mode'], mode], ['==', ['get', 'stale'], stale ? 'yes' : 'no']],
              layout: { 'icon-image': icon, 'icon-size': 1, 'icon-allow-overlap': true },
            });
          }
        }
        map.addSource('near', { type: 'geojson', data: { type: 'FeatureCollection', features: [] } });
        map.addLayer({ id: 'near-fill', type: 'fill', source: 'near', paint: { 'fill-color': '#8a5300', 'fill-opacity': 0.12 } });
        map.addLayer({ id: 'near-line', type: 'line', source: 'near', paint: { 'line-color': '#8a5300', 'line-width': 2 } });
        map.on('click', 'clusters', async (e: any) => {
          const feats = map.queryRenderedFeatures(e.point, { layers: ['clusters'] });
          if (!feats.length) return;
          const clusterId = feats[0].properties.cluster_id;
          const zoom = await map.getSource('farms').getClusterExpansionZoom(clusterId);
          map.easeTo({ center: feats[0].geometry.coordinates, zoom });
        });
        const pinLayers = modes.flatMap(([m]) => [`pins-${m}-f`, `pins-${m}-s`]);
        map.on('click', pinLayers, (e: any) => {
          const f = e.features?.[0];
          if (!f) return;
          const pr = f.properties;
          const box = el('div');
          const h = el('p'); h.appendChild(el('strong', undefined, pr.name)); box.appendChild(h);
          box.appendChild(el('p', undefined, [pr.commune, pr.country].filter(Boolean).join(' · ')));
          if (pr.species) box.appendChild(el('p', undefined, pr.species));
          if (pr.products) box.appendChild(el('p', undefined, pr.products));
          if (pr.validation_mode) box.appendChild(el('p', undefined, codeLabel('validation_mode', pr.validation_mode)));
          if (pr.verified) box.appendChild(el('p', 'note', pr.verified));
          if (pr.stale === 'yes') box.appendChild(el('p', undefined, S.stale));
          const link = el('a', undefined, (S.viewFarmTpl ?? '').split('{name}').join(pr.name));
          link.href = pr.url;
          box.appendChild(link);
          const cmp = el('button', 'btn btn-secondary', S.compare);
          cmp.type = 'button'; cmp.dataset.compare = pr.slug;
          cmp.setAttribute('aria-pressed', readCompare().includes(pr.slug) ? 'true' : 'false');
          box.appendChild(document.createTextNode(' '));
          box.appendChild(cmp);
          new maplibregl.Popup({ offset: 18 }).setLngLat(e.lngLat).setDOMContent(box).addTo(map);
        });
        map.on('click', (e: any) => {
          if (!picking) return;
          picking = false;
          nearCenter = { lat: e.lngLat.lat, lng: e.lngLat.lng };
          drawNearCircle();
          void refresh(true);
        });
        updateMapData();
        wireShortcuts();
      });
    } catch {
      const fb = $('#map-fallback');
      if (fb) fb.hidden = false;
      if (window.innerWidth < 1000) showView('list');
    } finally {
      mapLoading = false;
    }
  }
  function drawNearCircle(): void {
    if (!map?.getSource?.('near')) return;
    const data = nearCenter ? {
      type: 'FeatureCollection',
      features: [{ type: 'Feature', geometry: { type: 'Polygon', coordinates: circlePolygon(nearCenter, nearRadius) }, properties: {} }],
    } : { type: 'FeatureCollection', features: [] };
    map.getSource('near').setData(data);
  }
  function updateMapData(): void {
    if (!map?.getSource?.('farms')) return;
    map.getSource('farms').setData(features(current.length || nearCenter ? current : (all ?? [])));
    drawNearCircle();
  }
  function flyTo(center: [number, number], zoom: number): void {
    if (!map) { void initMap(); return; }
    map.flyTo({ center, zoom });
  }
  function wireShortcuts(): void {
    document.querySelectorAll<HTMLButtonElement>('[data-flyto]').forEach((b) => {
      b.onclick = () => {
        const [lng, lat, zoom] = (b.dataset.flyto ?? '').split(',').map(Number);
        if ([lng, lat, zoom].some(Number.isNaN)) return;
        if (!map) { void initMap().then(() => flyTo([lng, lat], zoom)); }
        else flyTo([lng, lat], zoom);
      };
    });
  }

  function showView(which: 'map' | 'list'): void {
    const isMapBtn = $('#view-map');
    const isListBtn = $('#view-list');
    isMapBtn?.setAttribute('aria-pressed', which === 'map' ? 'true' : 'false');
    isListBtn?.setAttribute('aria-pressed', which === 'list' ? 'true' : 'false');
    if (window.innerWidth < 1000) {
      if (mapBox) mapBox.hidden = which !== 'map';
      if (listBox) listBox.hidden = which !== 'list';
    } else {
      if (mapBox) mapBox.hidden = false;
      if (listBox) listBox.hidden = false;
    }
    if (which === 'map') void initMap();
  }

  function updateTray(sel: string[]): void {
    if (trayEl) trayEl.hidden = sel.length === 0;
    if (trayLink) trayLink.href = `/${cfg.lang}/compare/?ids=${sel.join(',')}`;
    const n = $('#tray-count');
    if (n) n.textContent = String(sel.length);
  }

  initCompareToggle((sel) => updateTray(sel));
  updateTray(readCompare());

  const countrySel = $<HTMLSelectElement>('#f-country');
  countrySel?.addEventListener('change', () => {
    updateRegionOptions(countrySel.value);
    const r = $<HTMLSelectElement>('#f-region');
    if (r && countrySel.value && r.value && !REGIONS_MATCH(r.value, countrySel.value)) r.value = '';
    void refresh(true);
  });
  function REGIONS_MATCH(code: string, country: string): boolean {
    const opt = $<HTMLOptionElement>(`#f-region option[value="${code}"]`);
    return opt?.dataset.country === country;
  }
  form.addEventListener('input', () => { void loadData().then(() => refresh(true)); });
  form.addEventListener('change', () => { void loadData().then(() => refresh(true)); });
  form.addEventListener('submit', (e) => { e.preventDefault(); void refresh(true); });
  $('#clear-filters')?.addEventListener('click', () => {
    applyToForm(emptyFilters());
    nearCenter = null; drawNearCircle();
    void refresh(true);
  });
  chipsEl?.addEventListener('click', (e) => {
    const b = (e.target as HTMLElement).closest<HTMLButtonElement>('[data-remove]');
    if (b?.dataset.remove) removeChip(b.dataset.remove);
  });
  $('#remove-last')?.addEventListener('click', () => {
    const items = chipItems(collect());
    const last = items[items.length - 1];
    if (last) removeChip(last.key);
  });
  $('#widen')?.addEventListener('click', () => {
    const r = $<HTMLSelectElement>('#f-region'); if (r) r.value = '';
    void refresh(true);
  });

  $('#view-map')?.addEventListener('click', () => showView('map'));
  $('#view-list')?.addEventListener('click', () => showView('list'));
  $('#show-map')?.addEventListener('click', () => { showView('map'); void initMap(); });
  wireShortcuts();

  const radiusSel = $<HTMLSelectElement>('#radius');
  radiusSel?.addEventListener('change', () => { nearRadius = Number(radiusSel.value) || 50; drawNearCircle(); if (nearCenter) void refresh(true); });
  $('#try-larger')?.addEventListener('click', () => {
    nearRadius = nearRadius >= 100 ? 100 : nearRadius < 50 ? 50 : 100;
    if (radiusSel) radiusSel.value = String(nearRadius);
    drawNearCircle();
    void refresh(true);
  });
  $('#pick-point')?.addEventListener('click', async () => {
    picking = true;
    const status = $('#nearme-status');
    if (status) status.textContent = S.choosePointHint;
    showView('map');
    await initMap();
  });
  $('#nearme-btn')?.addEventListener('click', () => {
    const status = $('#nearme-status');
    if (!('geolocation' in navigator)) { if (status) status.textContent = S.geoUnavailable; return; }
    // Uniquement après ce clic ; la position ne quitte jamais l'appareil.
    navigator.geolocation.getCurrentPosition(
      (pos) => { nearCenter = { lat: pos.coords.latitude, lng: pos.coords.longitude }; drawNearCircle(); void refresh(true); },
      () => { if (status) status.textContent = S.geoDenied; },
      { enableHighAccuracy: false, timeout: 15000 },
    );
  });

  applyToForm(paramsToFilters(new URLSearchParams(location.search)));
  void loadData().then(() => refresh(false));

  if (!window.matchMedia('(min-width: 1000px)').matches) showView('list');
  if (window.matchMedia('(min-width: 1000px)').matches) {
    const ric = (window as any).requestIdleCallback as ((cb: () => void, opts?: object) => void) | undefined;
    if (ric) ric(() => { void initMap(); }, { timeout: 3000 });
    else window.setTimeout(() => { void initMap(); }, 1500);
  }
}
