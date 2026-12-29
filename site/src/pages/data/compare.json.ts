import type { APIRoute } from 'astro';
import { DETAIL_PRODUCERS } from '../../lib/data';

// Données légères du comparateur (textes déjà publiés sur les fiches).
export const GET: APIRoute = () => {
  const rows = DETAIL_PRODUCERS.map((p) => ({
    slug: p.slug,
    farm_name: p.farm_name,
    country_code: p.country_code,
    region_name: p.region_name,
    commune: p.commune,
    species: p.species,
    breeds: p.breeds,
    products: p.products,
    diet_details: p.diet_details,
    grazing_practices: p.grazing_practices,
    farming_modes: p.farming_modes,
    finishing_protocol: p.finishing_protocol,
    label_names: (p as any).label_names ?? [],
    validation_mode: p.validation_mode,
    last_verified_at: p.last_verified_at,
    last_written_confirmation_at: p.last_written_confirmation_at,
    direct_sale: p.direct_sale,
    online_order: p.online_order,
    delivery: p.delivery,
    farm_stay: p.farm_stay,
  }));
  return new Response(JSON.stringify(rows), {
    headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=3600' },
  });
};
