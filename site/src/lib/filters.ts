import type { PublicProducer } from '../types/producer';

export interface FilterState {
  q: string;
  country: string;
  region: string;
  species: string[];
  product: string[];
  mode: string[];
  direct: boolean;
  online: boolean;
  delivery: boolean;
  stay: boolean;
  stayTypes: string[];
  validation: string[];
}

export function emptyFilters(): FilterState {
  return { q: '', country: '', region: '', species: [], product: [], mode: [], direct: false, online: false, delivery: false, stay: false, stayTypes: [], validation: [] };
}

export function normalizeText(s: string): string {
  return s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();
}

function includesAny(have: string[], want: string[]): boolean {
  return want.length === 0 || want.some((w) => have.includes(w));
}

/** OU dans un filtre, ET entre filtres ; « Oui » n'inclut que YES (jamais UNKNOWN). */
export function applyFilters(list: PublicProducer[], f: FilterState): PublicProducer[] {
  const q = normalizeText(f.q.trim());
  return list.filter((p) => {
    if (q) {
      const hay = normalizeText(`${p.farm_name} ${p.commune ?? ''} ${p.region_name ?? ''}`);
      if (!hay.includes(q)) return false;
    }
    if (f.country && p.country_code !== f.country) return false;
    if (f.region && p.nuts2_code !== f.region) return false;
    if (!includesAny(p.species ?? [], f.species)) return false;
    if (!includesAny(p.products ?? [], f.product)) return false;
    if (!includesAny(p.farming_modes ?? [], f.mode)) return false;
    if (f.validation.length && (!p.validation_mode || !f.validation.includes(p.validation_mode))) return false;
    if (f.direct && p.direct_sale !== 'YES') return false;
    if (f.online && p.online_order !== 'YES') return false;
    if (f.delivery && p.delivery !== 'YES') return false;
    if (f.stay || f.stayTypes.length) {
      if (p.farm_stay !== 'YES') return false;
      if (f.stayTypes.length && !f.stayTypes.some((t) => (p.farm_stay_types ?? []).includes(t as never))) return false;
    }
    return true;
  });
}

export function filtersToParams(f: FilterState): URLSearchParams {
  const sp = new URLSearchParams();
  if (f.q.trim()) sp.set('q', f.q.trim());
  if (f.country) sp.set('country', f.country);
  if (f.region) sp.set('region', f.region);
  const multi: [string, string[]][] = [['species', f.species], ['product', f.product], ['mode', f.mode], ['validation', f.validation]];
  for (const [k, v] of multi) if (v.length) sp.set(k, v.join(','));
  if (f.direct) sp.set('direct', 'yes');
  if (f.online) sp.set('online', 'yes');
  if (f.delivery) sp.set('delivery', 'yes');
  const stay: string[] = [];
  if (f.stay) stay.push('yes');
  stay.push(...f.stayTypes);
  if (stay.length) sp.set('stay', stay.join(','));
  return sp;
}

export function paramsToFilters(sp: URLSearchParams): FilterState {
  const csv = (k: string) => (sp.get(k) ?? '').split(',').map((s) => s.trim()).filter(Boolean);
  const stay = csv('stay');
  return {
    q: sp.get('q') ?? '', country: sp.get('country') ?? '', region: sp.get('region') ?? '',
    species: csv('species'), product: csv('product'), mode: csv('mode'), validation: csv('validation'),
    direct: sp.get('direct') === 'yes', online: sp.get('online') === 'yes', delivery: sp.get('delivery') === 'yes',
    stay: stay.includes('yes'), stayTypes: stay.filter((s) => s !== 'yes'),
  };
}

/** Ne jamais envoyer un texte contenant e-mail ou téléphone (05 §7). */
export function containsContact(text: string): boolean {
  if (/@/.test(text)) return true;
  const digits = text.replace(/\D/g, '');
  return digits.length >= 7;
}
