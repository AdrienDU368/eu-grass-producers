import type { APIRoute } from 'astro';
import { PUBLIC_PRODUCERS } from '../../lib/data';

export const GET: APIRoute = () => new Response(JSON.stringify(PUBLIC_PRODUCERS), {
  headers: { 'Content-Type': 'application/json; charset=utf-8', 'Cache-Control': 'public, max-age=3600' },
});
