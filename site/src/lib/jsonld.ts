import { SITE_NAME, SITE_URL } from '../config/site';
import { absolute, canonical, countryPath, producerPath } from './urls';
import { countryName, t } from './i18n';

/** Sérialise du JSON-LD en neutralisant </script> (05 §16.4). */
export function jsonLdString(data: unknown): string {
  return JSON.stringify(data).replace(/</g, '\\u003c').replace(/>/g, '\\u003e');
}

export function websiteOrgLd(lang: string) {
  const home = canonical(lang, '/');
  return {
    '@context': 'https://schema.org',
    '@graph': [
      { '@type': 'WebSite', '@id': `${home}#website`, url: home, name: SITE_NAME, inLanguage: lang },
      {
        '@type': 'Organization', '@id': `${home}#org`, url: SITE_URL, name: SITE_NAME,
        logo: absolute('/og/fr.svg'),
      },
    ],
  };
}

export function collectionLd(lang: string, suffix: string, items: { slug: string; farm_name: string }[]) {
  const url = canonical(lang, suffix);
  return {
    '@context': 'https://schema.org',
    '@type': 'CollectionPage',
    '@id': `${url}#collection`,
    url,
    inLanguage: lang,
    mainEntity: {
      '@type': 'ItemList',
      numberOfItems: items.length,
      itemListElement: items.map((it, i) => ({
        '@type': 'ListItem',
        position: i + 1,
        url: absolute(producerPath(lang, it.slug)),
        name: it.farm_name,
      })),
    },
  };
}

function clean<T extends Record<string, unknown>>(obj: T): T {
  for (const k of Object.keys(obj)) if (obj[k] == null || obj[k] === '') delete obj[k];
  return obj;
}

export function producerLd(lang: string, p: any) {
  const url = canonical(lang, `/producers/${p.slug}/`);
  const address: Record<string, unknown> = clean({
    '@type': 'PostalAddress',
    streetAddress: p.address ?? undefined,
    postalCode: p.postal_code ?? undefined,
    addressLocality: p.commune ?? undefined,
    addressCountry: p.country_code,
  });
  const business: Record<string, unknown> = clean({
    '@type': 'LocalBusiness',
    '@id': `${url}#farm`,
    name: p.farm_name,
    url: p.website_url ?? undefined,
    telephone: p.public_phone ?? undefined,
    address,
    geo: p.lat != null && p.lng != null ? { '@type': 'GeoCoordinates', latitude: p.lat, longitude: p.lng } : undefined,
    mainEntityOfPage: url,
    inLanguage: lang,
  });
  const crumbs = [
    { '@type': 'ListItem', position: 1, name: t(lang, 'common.homeCrumb'), item: canonical(lang, '/') },
    { '@type': 'ListItem', position: 2, name: countryName(lang, p.country_code), item: absolute(countryPath(lang, p.country_code)) },
  ];
  if (p.region_name) crumbs.push({ '@type': 'ListItem', position: 3, name: p.region_name, item: absolute(countryPath(lang, p.country_code)) });
  crumbs.push({ '@type': 'ListItem', position: crumbs.length + 1, name: p.farm_name, item: url });
  return {
    '@context': 'https://schema.org',
    '@graph': [business, { '@type': 'BreadcrumbList', '@id': `${url}#breadcrumb`, itemListElement: crumbs }],
  };
}

export function glossaryLd(lang: string, terms: { term: string; definition: string; url?: string }[]) {
  const url = canonical(lang, '/glossary/');
  return {
    '@context': 'https://schema.org',
    '@type': 'DefinedTermSet',
    '@id': `${url}#glossary`,
    url,
    inLanguage: lang,
    hasDefinedTerm: terms.map((term) => clean({
      '@type': 'DefinedTerm',
      name: term.term,
      description: term.definition,
      url: term.url ?? undefined,
    })),
  };
}

export function observatoryLd(lang: string, analysed: number, published: number) {
  const url = canonical(lang, '/observatory/');
  return clean({
    '@context': 'https://schema.org',
    '@type': 'Dataset',
    '@id': `${url}#dataset`,
    name: t(lang, 'observatory.title'),
    url,
    inLanguage: lang,
    description: t(lang, 'observatory.disclaimer'),
    variableMeasured: [
      clean({ '@type': 'PropertyValue', name: t(lang, 'observatory.analysedLabel'), value: analysed }),
      clean({ '@type': 'PropertyValue', name: t(lang, 'observatory.publishedLabel'), value: published }),
    ],
    distribution: [
      { '@type': 'DataDownload', encodingFormat: 'text/csv', contentUrl: absolute('/data/observatory.csv') },
      { '@type': 'DataDownload', encodingFormat: 'image/svg+xml', contentUrl: absolute('/data/observatory.svg') },
    ],
  } as Record<string, unknown>);
}
