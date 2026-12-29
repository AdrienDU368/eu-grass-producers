import { SITE_URL, LANGUAGES, type Lang } from '../config/site';

export function langPath(lang: string, suffix = '/'): string {
  const s = suffix.startsWith('/') ? suffix : `/${suffix}`;
  return `/${lang}${s.endsWith('/') || s.includes('.') ? s : `${s}/`}`;
}
export function absolute(path: string): string {
  return `${SITE_URL}${path.startsWith('/') ? path : `/${path}`}`;
}
export function canonical(lang: string, suffix = '/'): string {
  return absolute(langPath(lang, suffix));
}
export function ogImage(lang: string): string {
  return absolute(`/og/${lang}.svg`);
}
export function producerPath(lang: string, slug: string): string {
  return langPath(lang, `/producers/${slug}/`);
}
export function countryPath(lang: string, code: string): string {
  return langPath(lang, `/countries/${code}/`);
}
export function allHreflang(suffix: string): { lang: string; href: string }[] {
  return [
    ...LANGUAGES.map((l) => ({ lang: l, href: canonical(l, suffix) })),
    { lang: 'x-default', href: canonical('en', suffix) },
  ];
}
export function isLangStrict(v: string): v is Lang {
  return (LANGUAGES as readonly string[]).includes(v);
}
export function switchLangPath(currentPath: string, target: string): string {
  const parts = currentPath.split('/').filter(Boolean);
  if (parts.length && (LANGUAGES as readonly string[]).includes(parts[0])) parts[0] = target;
  else parts.unshift(target);
  return `/${parts.join('/')}/`;
}
