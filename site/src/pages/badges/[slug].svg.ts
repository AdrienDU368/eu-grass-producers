import type { APIRoute } from 'astro';
import { DETAIL_PRODUCERS, BADGE_EXPORTS } from '../../lib/data';
import { badgeSvg } from '../../lib/badge';

export function getStaticPaths() {
  const slugs = new Map<string, { farmName?: string; suspended?: boolean }>();
  for (const p of DETAIL_PRODUCERS) slugs.set(p.slug, { farmName: p.farm_name });
  for (const b of BADGE_EXPORTS) {
    if (b.status === 'SUSPENDED') slugs.set(b.slug, { suspended: true, farmName: slugs.get(b.slug)?.farmName });
    else if (!slugs.has(b.slug)) slugs.set(b.slug, {});
  }
  return [...slugs.entries()].map(([slug, props]) => ({ params: { slug }, props }));
}

export const GET: APIRoute = (ctx) => {
  const props = (ctx.props ?? {}) as { farmName?: string; suspended?: boolean };
  return new Response(badgeSvg(props), {
    headers: { 'Content-Type': 'image/svg+xml; charset=utf-8', 'Cache-Control': 'public, max-age=86400' },
  });
};
