// Fonctions pures de fraîcheur : utilisables côté navigateur sans embarquer les dictionnaires.
export function daysSince(iso: string | null | undefined, now = new Date()): number | null {
  if (!iso) return null;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return null;
  return Math.max(0, Math.floor((now.getTime() - d.getTime()) / 86400000));
}

/** Vérification de plus de 6 mois (date calendaire). */
export function isStale(iso: string | null | undefined, now = new Date()): boolean {
  if (!iso) return false;
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return false;
  const limit = new Date(now);
  limit.setMonth(limit.getMonth() - 6);
  return d < limit;
}
