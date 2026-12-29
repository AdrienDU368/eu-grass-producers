import fr from '../i18n/fr.json';
import en from '../i18n/en.json';
import de from '../i18n/de.json';
import nl from '../i18n/nl.json';
import es from '../i18n/es.json';
import it from '../i18n/it.json';
import frC from '../i18n/codes/fr.json';
import enC from '../i18n/codes/en.json';
import deC from '../i18n/codes/de.json';
import nlC from '../i18n/codes/nl.json';
import esC from '../i18n/codes/es.json';
import itC from '../i18n/codes/it.json';
import { LANGUAGES, type Lang } from '../config/site';

export const DICTS: Record<string, unknown> = { fr, en, de, nl, es, it };
export const CODES: Record<string, unknown> = { fr: frC, en: enC, de: deC, nl: nlC, es: esC, it: itC };

function flatten(obj: unknown, prefix = '', out = new Set<string>()): Set<string> {
  if (obj && typeof obj === 'object') {
    for (const [k, v] of Object.entries(obj as Record<string, unknown>)) {
      const key = prefix ? `${prefix}.${k}` : k;
      if (v && typeof v === 'object') flatten(v, key, out);
      else out.add(key);
    }
  }
  return out;
}

// Le build doit échouer si une clé manque dans une langue active (05 §15).
const refKeys = flatten(DICTS.fr);
const refCodeKeys = flatten(CODES.fr);
for (const l of LANGUAGES) {
  const keys = flatten(DICTS[l]);
  const missing = [...refKeys].filter((k) => !keys.has(k));
  const extra = [...keys].filter((k) => !refKeys.has(k));
  if (missing.length || extra.length) throw new Error(`i18n ${l}: clés manquantes ${missing} / en trop ${extra}`);
  const ck = flatten(CODES[l]);
  const cm = [...refCodeKeys].filter((k) => !ck.has(k));
  const ce = [...ck].filter((k) => !refCodeKeys.has(k));
  if (cm.length || ce.length) throw new Error(`codes ${l}: clés manquantes ${cm} / en trop ${ce}`);
}

export function dict(lang: string): any {
  return DICTS[lang] ?? DICTS.fr;
}
export function codes(lang: string): any {
  return CODES[lang] ?? CODES.fr;
}
export function get(obj: any, path: string): string {
  const v = path.split('.').reduce((acc, p) => (acc == null ? acc : acc[p]), obj);
  return typeof v === 'string' ? v : path;
}
export function t(lang: string, path: string, vars?: Record<string, string | number>): string {
  let s = get(dict(lang), path);
  if (vars) for (const [k, v] of Object.entries(vars)) s = s.split(`{${k}}`).join(String(v));
  return s;
}
export function codeLabel(lang: string, family: string, code: string | null | undefined): string {
  if (!code) return t(lang, 'common.notSpecified');
  const v = codes(lang)?.[family]?.[code];
  return typeof v === 'string' ? v : code;
}
export function countryName(lang: string, code: string): string {
  try {
    return new Intl.DisplayNames([lang], { type: 'region' }).of(code) ?? code;
  } catch {
    return code;
  }
}
export function formatDate(lang: string, iso: string | null | undefined): string {
  if (!iso) return t(lang, 'common.notSpecified');
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return t(lang, 'common.notSpecified');
  try {
    return new Intl.DateTimeFormat(lang, { year: 'numeric', month: 'long', day: 'numeric' }).format(d);
  } catch {
    return iso.slice(0, 10);
  }
}
export function formatNumber(lang: string, n: number): string {
  try {
    return new Intl.NumberFormat(lang).format(n);
  } catch {
    return String(n);
  }
}
export function langStaticPaths() {
  return LANGUAGES.map((lang) => ({ params: { lang } }));
}
export function isLang(v: string | undefined): v is Lang {
  return !!v && (LANGUAGES as readonly string[]).includes(v);
}
