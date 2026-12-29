export interface LatLng { lat: number; lng: number }

/** Haversine, R = 6 371 km (05 §6.5), calculé sur l'appareil du visiteur. */
export function haversineKm(a: LatLng, b: LatLng): number {
  const R = 6371;
  const toRad = (d: number) => (d * Math.PI) / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLng = toRad(b.lng - a.lng);
  const h = Math.sin(dLat / 2) ** 2 + Math.cos(toRad(a.lat)) * Math.cos(toRad(b.lat)) * Math.sin(dLng / 2) ** 2;
  return 2 * R * Math.asin(Math.min(1, Math.sqrt(h)));
}

export function withDistance<T extends { lat: number | null; lng: number | null }>(list: T[], from: LatLng): (T & { distanceKm: number })[] {
  return list
    .filter((p) => p.lat != null && p.lng != null)
    .map((p) => ({ ...p, distanceKm: haversineKm(from, { lat: p.lat as number, lng: p.lng as number }) }))
    .sort((x, y) => x.distanceKm - y.distanceKm);
}

/** Polygone approximatif d'un cercle (pour l'affichage du rayon sur la carte). */
export function circlePolygon(center: LatLng, radiusKm: number, points = 64): number[][][] {
  const coords: number[][] = [];
  for (let i = 0; i <= points; i++) {
    const bearing = (i / points) * 2 * Math.PI;
    const d = radiusKm / 6371;
    const lat1 = (center.lat * Math.PI) / 180;
    const lng1 = (center.lng * Math.PI) / 180;
    const lat2 = Math.asin(Math.sin(lat1) * Math.cos(d) + Math.cos(lat1) * Math.sin(d) * Math.cos(bearing));
    const lng2 = lng1 + Math.atan2(
      Math.sin(bearing) * Math.sin(d) * Math.cos(lat1),
      Math.cos(d) - Math.sin(lat1) * Math.sin(lat2),
    );
    coords.push([(lng2 * 180) / Math.PI, (lat2 * 180) / Math.PI]);
  }
  return [coords];
}
