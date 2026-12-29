import type { APIRoute } from 'astro';
import { STATS, COUNTRY_CODES, countryStatsEntry } from '../../lib/data';

export const GET: APIRoute = () => {
  const lines = ['country_code,analysed,published,published_share_percent'];
  for (const code of COUNTRY_CODES) {
    const { analysed, published } = countryStatsEntry(code);
    const share = analysed >= 30 && analysed > 0 ? Math.round((published / analysed) * 100) : '';
    lines.push(`${code},${analysed},${published},${share}`);
  }
  lines.push(`TOTAL,${STATS.analysed_total ?? 0},${STATS.published_total ?? 0},${(STATS.analysed_total ?? 0) >= 30 && (STATS.analysed_total ?? 0) > 0 ? Math.round(((STATS.published_total ?? 0) / (STATS.analysed_total as number)) * 100) : ''}`);
  lines.push(`# EU Grass Producers observatory - generated_at:${STATS.generated_at ?? ''}`);
  return new Response(lines.join('\n') + '\n', {
    headers: { 'Content-Type': 'text/csv; charset=utf-8', 'Content-Disposition': 'attachment; filename="observatory.csv"' },
  });
};
