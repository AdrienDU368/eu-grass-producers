import type { APIRoute } from 'astro';
import { badgeSvg } from '../../lib/badge';

export const GET: APIRoute = () => new Response(badgeSvg({ neutral: true }), {
  headers: { 'Content-Type': 'image/svg+xml; charset=utf-8', 'Cache-Control': 'public, max-age=86400' },
});
