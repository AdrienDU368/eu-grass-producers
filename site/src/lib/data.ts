import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import type { PublicProducer, PublicProducerDetail, Region, Stats } from '../types/producer';
import regionsJson from '../data/regions.json';
import statsJson from '../../public/data/stats.json';

export const REGIONS = regionsJson as Region[];
export const COUNTRY_CODES: string[] = [...new Set(REGIONS.map((r) => r.country_code))].sort();
export const STATS = statsJson as unknown as Stats;

const dataDir = join(process.cwd(), '.data');

function readJson<T>(name: string, fallback: T): T {
  const path = join(dataDir, name);
  if (!existsSync(path)) return fallback;
  try {
    const parsed = JSON.parse(readFileSync(path, 'utf8'));
    return (parsed ?? fallback) as T;
  } catch {
    return fallback;
  }
}

/** Fiches détaillées exportées au build (site/.data/), [] si absent : site vide, jamais inventé. */
export const DETAIL_PRODUCERS: PublicProducerDetail[] = (() => {
  const rows = readJson<unknown>('producers-detail.json', []);
  if (!Array.isArray(rows)) return [];
  return rows
    .filter((r): r is PublicProducerDetail => !!r && typeof r === 'object' && typeof (r as any).slug === 'string')
    .sort((a, b) => String(b.published_at ?? '').localeCompare(String(a.published_at ?? '')));
})();

const PUBLIC_FIELDS: (keyof PublicProducer)[] = [
  'slug', 'farm_name', 'country_code', 'nuts2_code', 'region_name', 'commune', 'lat', 'lng',
  'species', 'products', 'farming_modes', 'direct_sale', 'online_order', 'delivery', 'farm_stay',
  'farm_stay_types', 'validation_mode', 'label_names', 'last_verified_at',
  'last_written_confirmation_at', 'published_at', 'stock_out_until',
];

/** producers.json du navigateur : seuls les champs PublicProducer (05 §4), jamais e-mail/téléphone. */
export function sanitizePublic(rows: unknown): PublicProducer[] {
  if (!Array.isArray(rows)) return [];
  return rows
    .filter((r) => r && typeof r === 'object' && typeof (r as any).slug === 'string')
    .map((r) => {
      const out: Record<string, unknown> = {};
      for (const f of PUBLIC_FIELDS) out[f] = (r as any)[f] ?? null;
      out.species = Array.isArray(out.species) ? out.species : [];
      out.products = Array.isArray(out.products) ? out.products : [];
      out.farming_modes = Array.isArray(out.farming_modes) ? out.farming_modes : [];
      out.farm_stay_types = Array.isArray(out.farm_stay_types) ? out.farm_stay_types : [];
      out.label_names = Array.isArray(out.label_names) ? out.label_names : [];
      return out as unknown as PublicProducer;
    });
}

export const PUBLIC_PRODUCERS: PublicProducer[] = (() => {
  const fromFile = readJson<unknown>('producers.json', null);
  if (fromFile) return sanitizePublic(fromFile);
  // Repli : dériver la liste publique des fiches détaillées exportées.
  return DETAIL_PRODUCERS.map((d) => ({
    slug: d.slug, farm_name: d.farm_name, country_code: d.country_code, nuts2_code: d.nuts2_code,
    region_name: d.region_name, commune: d.commune, lat: d.lat, lng: d.lng, species: d.species,
    products: d.products, farming_modes: d.farming_modes, direct_sale: d.direct_sale,
    online_order: d.online_order, delivery: d.delivery, farm_stay: d.farm_stay,
    farm_stay_types: d.farm_stay_types, validation_mode: d.validation_mode,
    label_names: [], last_verified_at: d.last_verified_at,
    last_written_confirmation_at: d.last_written_confirmation_at,
    published_at: d.published_at, stock_out_until: d.stock_out_until,
  }));
})();

export interface BadgeExport { slug: string; status?: string }
export const BADGE_EXPORTS: BadgeExport[] = (() => {
  const rows = readJson<unknown>('badges.json', []);
  if (!Array.isArray(rows)) return [];
  return rows.filter((r): r is BadgeExport => !!r && typeof r === 'object' && typeof (r as any).slug === 'string');
})();

export function detailBySlug(slug: string): PublicProducerDetail | undefined {
  return DETAIL_PRODUCERS.find((p) => p.slug === slug);
}
export function byCountry(code: string): PublicProducerDetail[] {
  return DETAIL_PRODUCERS.filter((p) => p.country_code === code);
}
export function regionsForCountry(code: string): Region[] {
  return REGIONS.filter((r) => r.country_code === code);
}
export function countryStatsEntry(code: string): { published: number; analysed: number } {
  const v = (STATS.by_country ?? {})[code];
  if (typeof v === 'number') return { published: v, analysed: STATS.analysed_total ?? 0 };
  if (v && typeof v === 'object') return { published: v.published ?? 0, analysed: v.analysed ?? 0 };
  return { published: 0, analysed: 0 };
}
export function countByCountry(): Record<string, number> {
  const out: Record<string, number> = {};
  for (const p of DETAIL_PRODUCERS) out[p.country_code] = (out[p.country_code] ?? 0) + 1;
  return out;
}
export function countByRegion(): Record<string, number> {
  const out: Record<string, number> = {};
  for (const p of DETAIL_PRODUCERS) if (p.nuts2_code) out[p.nuts2_code] = (out[p.nuts2_code] ?? 0) + 1;
  return out;
}
