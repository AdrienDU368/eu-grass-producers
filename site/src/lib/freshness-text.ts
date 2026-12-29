import { t } from './i18n';
import { daysSince } from './freshness';

export function freshnessText(lang: string, iso: string | null | undefined, now = new Date()): string {
  const days = daysSince(iso, now);
  if (days == null) return t(lang, 'common.notSpecified');
  if (days === 0) return t(lang, 'producer.verifiedToday');
  if (days === 1) return t(lang, 'producer.verifiedYesterday');
  return t(lang, 'producer.verifiedTpl', { days });
}

export const FRESHNESS_STRINGS = (lang: string) => ({
  today: t(lang, 'producer.verifiedToday'),
  yesterday: t(lang, 'producer.verifiedYesterday'),
  tpl: t(lang, 'producer.verifiedTpl'),
});
