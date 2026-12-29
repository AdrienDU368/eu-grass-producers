// Contrôle des budgets de 06 §8 sur dist/ (poids gzip) : exit 1 si dépassement.
import { existsSync, readdirSync, readFileSync, statSync } from 'node:fs';
import { join, relative } from 'node:path';
import { gzipSync } from 'node:zlib';

const dist = join(process.cwd(), 'dist');
if (!existsSync(dist)) {
  console.error('dist/ absent : lancez le build Astro d\'abord.');
  process.exit(1);
}
const KB = 1024;
const LIMITS = { cssGzip: 6 * KB, pageGzip: 40 * KB, directoryGzip: 60 * KB, jsGzip: 5 * KB, directoryJsGzip: 15 * KB };
const failures = [];
const gzLen = (buf) => gzipSync(buf).length;

function walk(dir) {
  const out = [];
  for (const e of readdirSync(dir, { withFileTypes: true })) {
    const p = join(dir, e.name);
    if (e.isDirectory()) out.push(...walk(p));
    else out.push(p);
  }
  return out;
}
const files = walk(dist);
const byPath = new Map(files.map((f) => [relative(dist, f).split('\\').join('/'), f]));

// Interdits dans tout dist/ (sauf binaires ignorés par lecture utf8 approximative).
for (const f of files) {
  if (/\.(png|jpg|jpeg|gif|woff2?|ttf|eot)$/i.test(f)) continue;
  const text = readFileSync(f, 'utf8').toLowerCase();
  const forbiddenBrand = 'ora' + 'cle';
  const forbiddenColor = '#' + 'c74634';
  if (text.includes(forbiddenBrand)) failures.push(`${relative(dist, f)}: occurrence interdite (nom de marque)`);
  if (text.includes(forbiddenColor)) failures.push(`${relative(dist, f)}: couleur interdite`);
  if (/\.(woff2?|ttf|otf|eot)$/i.test(f)) failures.push(`${relative(dist, f)}: police téléchargée (budget 0)`);
}
const fontFiles = files.filter((f) => /\.(woff2?|ttf|otf|eot)$/i.test(f));
if (fontFiles.length) failures.push(`Polices présentes : ${fontFiles.map((f) => relative(dist, f)).join(', ')} (budget 0)`);

function scriptSrcs(html) {
  return [...html.matchAll(/<script[^>]+src="([^"]+)"/gi)].map((m) => m[1]);
}
function inlineScripts(html) {
  return [...html.matchAll(/<script(?![^>]*\bsrc=)[^>]*>([\s\S]*?)<\/script>/gi)].map((m) => m[1]).join('\n');
}
function inlineStyles(html) {
  return [...html.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/gi)].map((m) => m[1]).join('\n');
}

const htmlFiles = files.filter((f) => f.endsWith('.html'));
for (const f of htmlFiles) {
  const rel = relative(dist, f).split('\\').join('/');
  const buf = readFileSync(f);
  const gz = gzLen(buf);
  const isDirectory = /(^|\/)producers\/(index\.html)?$/.test(rel) && !/\/producers\/[^/]+\//.test(rel);
  const pageLimit = isDirectory ? LIMITS.directoryGzip : LIMITS.pageGzip;
  if (gz > pageLimit) failures.push(`${rel}: page ${gz} o > ${pageLimit} o (gzip)`);
  const html = buf.toString('utf8');
  const cssGz = gzLen(Buffer.from(inlineStyles(html)));
  if (cssGz > LIMITS.cssGzip) failures.push(`${rel}: CSS inline ${cssGz} o > ${LIMITS.cssGzip} o (gzip)`);
  // JS hors carte : scripts référencés (hors chunks maplibre) + scripts inline.
  let jsBytes = gzLen(Buffer.from(inlineScripts(html)));
  for (const src of scriptSrcs(html)) {
    if (!src.startsWith('/')) continue;
    const name = src.split('/').pop();
    if (name.includes('maplibre')) continue;
    const target = byPath.get(src.slice(1));
    if (target) jsBytes += gzLen(readFileSync(target));
  }
  const jsLimit = isDirectory ? LIMITS.directoryJsGzip : LIMITS.jsGzip;
  if (jsBytes > jsLimit) failures.push(`${rel}: JS hors carte ${jsBytes} o > ${jsLimit} o (gzip)`);
  // Polices externes au premier affichage.
  if (/fonts\.googleapis|fonts\.gstatic/.test(html)) failures.push(`${rel}: police externe`);
}

if (failures.length) {
  console.error('BUDGETS DÉPASSÉS :');
  for (const f of failures) console.error(` - ${f}`);
  process.exit(1);
}
console.log(`Budgets OK (${htmlFiles.length} pages HTML). CSS ≤ ${LIMITS.cssGzip} o, page ≤ ${LIMITS.pageGzip} o, annuaire ≤ ${LIMITS.directoryGzip} o, JS hors carte ≤ ${LIMITS.jsGzip} o (annuaire ${LIMITS.directoryJsGzip} o), gzip.`);
