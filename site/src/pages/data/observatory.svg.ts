import type { APIRoute } from 'astro';
import { STATS, COUNTRY_CODES, countryStatsEntry } from '../../lib/data';
import { escapeXml } from '../../lib/badge';

export const GET: APIRoute = () => {
  const rows = COUNTRY_CODES.map((code) => ({ code, ...countryStatsEntry(code) }))
    .filter((r) => r.analysed > 0)
    .sort((a, b) => b.analysed - a.analysed)
    .slice(0, 12);
  const max = Math.max(1, ...rows.map((r) => r.analysed));
  const bar = (x: number, y: number, w: number, color: string) => `<rect x="${x}" y="${y}" width="${Math.round(w)}" height="14" fill="${color}"/>`;
  let y = 70;
  const bars = rows.map((r) => {
    const publishedW = (680 * r.published) / max;
    const analysedW = (680 * r.analysed) / max;
    const s = `${bar(110, y, analysedW, '#d6e5e5')}${bar(110, y, publishedW, '#33553c')}<text x="104" y="${y + 12}" text-anchor="end" font-family="sans-serif" font-size="12" fill="#161513">${escapeXml(r.code)}</text><text x="800" y="${y + 12}" font-family="sans-serif" font-size="12" fill="#161513">${r.analysed >= 30 ? `${Math.round((r.published / r.analysed) * 100)} %` : 'n < 30'}</text>`;
    y += 24;
    return s;
  }).join('');
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="900" height="${Math.max(160, y + 50)}" viewBox="0 0 900 ${Math.max(160, y + 50)}"><rect width="900" height="${Math.max(160, y + 50)}" fill="#ffffff"/><text x="20" y="30" font-family="Georgia, serif" font-size="20" fill="#33553c">EU Grass Producers — Observatory</text><text x="20" y="52" font-family="sans-serif" font-size="12" fill="#5c5650">Analysed ${(STATS.analysed_total ?? 0)} · Published ${(STATS.published_total ?? 0)} · ${escapeXml(String(STATS.generated_at ?? ''))}</text>${bars}<text x="20" y="${y + 24}" font-family="sans-serif" font-size="11" fill="#5c5650">Source: EU Grass Producers. These figures do not describe every farm in Europe.</text></svg>`;
  return new Response(svg, {
    headers: { 'Content-Type': 'image/svg+xml; charset=utf-8', 'Content-Disposition': 'attachment; filename="observatory.svg"' },
  });
};
