import { existsSync, readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { defineConfig } from 'astro/config';
import sitemap from '@astrojs/sitemap';
import { SITE_URL, LANGUAGES } from './src/config/site.ts';

const here = fileURLToPath(new URL('.', import.meta.url));
let publishedCountries = new Set();
const detailPath = `${here}.data/producers-detail.json`;
if (existsSync(detailPath)) {
  try {
    const rows = JSON.parse(readFileSync(detailPath, 'utf8'));
    if (Array.isArray(rows)) publishedCountries = new Set(rows.map((r) => r.country_code));
  } catch { /* export absent ou illisible : aucune page pays indexée */ }
}
const countryRe = /\/countries\/([A-Z]{2})\//;

export default defineConfig({
  site: SITE_URL,
  build: { inlineStylesheets: 'always' },
  i18n: {
    locales: [...LANGUAGES],
    defaultLocale: 'fr',
    routing: { prefixDefaultLocale: true, redirectToDefaultLocale: false },
  },
  integrations: [
    sitemap({
      filter: (page) => {
        if (page.includes('/compare/') || page.includes('/farmer/update/')) return false;
        const m = page.match(countryRe);
        if (m && !publishedCountries.has(m[1])) return false;
        return true;
      },
    }),
  ],
});
