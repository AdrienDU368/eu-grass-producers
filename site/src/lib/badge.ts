export function escapeXml(s: string): string {
  return s.replace(/[<>&"']/g, (c) => ({ '<': '&lt;', '>': '&gt;', '&': '&amp;', '"': '&quot;', "'": '&apos;' }[c] as string));
}

export function badgeSvg(opts: { farmName?: string; suspended?: boolean; neutral?: boolean }): string {
  const border = opts.suspended ? '#5c5650' : '#33553c';
  if (opts.neutral) {
    return `<svg xmlns="http://www.w3.org/2000/svg" width="180" height="60" viewBox="0 0 180 60" role="img" aria-label="EU Grass Producers"><rect x="1" y="1" width="178" height="58" fill="#ffffff" stroke="#5c5650" stroke-width="2"/><text x="90" y="26" text-anchor="middle" font-family="Georgia, serif" font-size="13" fill="#161513">EU Grass Producers</text><text x="90" y="44" text-anchor="middle" font-family="sans-serif" font-size="10" fill="#5c5650">100% Grass-Fed — Zero Grain</text></svg>`;
  }
  const title = opts.suspended ? 'Vérification suspendue' : 'Verified 100% Grass-Fed';
  const name = opts.farmName ? escapeXml(opts.farmName.slice(0, 34)) : 'EU Grass Producers';
  const sub = opts.suspended ? 'EU Grass Producers' : 'Zero Grain · EU Grass Producers';
  return `<svg xmlns="http://www.w3.org/2000/svg" width="180" height="60" viewBox="0 0 180 60" role="img" aria-label="${escapeXml(title)} — ${name}"><rect x="1" y="1" width="178" height="58" fill="#ffffff" stroke="${border}" stroke-width="2"/><text x="90" y="22" text-anchor="middle" font-family="Georgia, serif" font-size="12" fill="#161513">${escapeXml(title)}</text><text x="90" y="38" text-anchor="middle" font-family="sans-serif" font-size="10" fill="#161513">${name}</text><text x="90" y="52" text-anchor="middle" font-family="sans-serif" font-size="8" fill="#5c5650">${escapeXml(sub)}</text></svg>`;
}
