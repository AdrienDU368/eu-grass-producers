// Génère une image de partage SVG 1200×630 par langue (public/og/{l}.svg).
// Pas de PNG : un SVG simple, non chargé par les pages, sous les 100 Ko.
import { mkdirSync, writeFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

const root = join(dirname(fileURLToPath(import.meta.url)), '..');
const langs = {
  fr: ['Des élevages européens nourris à 100 % herbe et foin', 'EU Grass Producers'],
  en: ['European farms fed 100% grass and hay', 'EU Grass Producers'],
  de: ['Europäische Betriebe, gefüttert mit 100 % Gras und Heu', 'EU Grass Producers'],
  nl: ['Europese bedrijven gevoerd met 100% gras en hooi', 'EU Grass Producers'],
  es: ['Granjas europeas alimentadas con 100% hierba y heno', 'EU Grass Producers'],
  it: ['Aziende europee alimentate con 100% erba e fieno', 'EU Grass Producers'],
};
mkdirSync(join(root, 'public/og'), { recursive: true });
for (const [l, [line, brand]] of Object.entries(langs)) {
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="630" viewBox="0 0 1200 630"><rect width="1200" height="630" fill="#f1efed"/><rect width="1200" height="110" fill="#33553c"/><text x="80" y="72" font-family="Georgia, serif" font-size="44" fill="#ffffff">${brand}</text><rect x="80" y="250" width="40" height="4" fill="#f0cc71"/><text x="80" y="330" font-family="Georgia, serif" font-size="52" fill="#161513">${line}</text><text x="80" y="410" font-family="sans-serif" font-size="26" fill="#5c5650">100% grass and hay · 0% grain</text></svg>`;
  writeFileSync(join(root, `public/og/${l}.svg`), svg);
}
console.log('og ok');
