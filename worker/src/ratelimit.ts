// Limites de débit. L'empreinte visiteur est un HMAC-SHA-256 (HASH_PEPPER) de
// IP + agent utilisateur + jour UTC : l'adresse IP n'est jamais stockée en clair (05 §13.2).
import { hmacSha256Hex } from './crypto.js';

/** Limiteur en mémoire, par isolate (FILET rapide ; la limite durable est comptée en base quand une table existe). */
export class MemoryRateLimiter {
  private readonly hits = new Map<string, number[]>();

  constructor(
    private readonly limit: number,
    private readonly windowMs: number,
  ) {}

  /** Vrai si la demande est acceptée (et enregistrée). */
  tryAcquire(key: string, nowMs: number = Date.now()): boolean {
    const cutoff = nowMs - this.windowMs;
    const stamps = (this.hits.get(key) ?? []).filter((t) => t > cutoff);
    if (stamps.length >= this.limit) {
      this.hits.set(key, stamps);
      return false;
    }
    stamps.push(nowMs);
    this.hits.set(key, stamps);
    if (this.hits.size > 10000) this.prune(nowMs);
    return true;
  }

  count(key: string, nowMs: number = Date.now()): number {
    const cutoff = nowMs - this.windowMs;
    return (this.hits.get(key) ?? []).filter((t) => t > cutoff).length;
  }

  private prune(nowMs: number): void {
    const cutoff = nowMs - this.windowMs;
    for (const [key, stamps] of this.hits) {
      const kept = stamps.filter((t) => t > cutoff);
      if (kept.length === 0) this.hits.delete(key);
      else this.hits.set(key, kept);
    }
  }
}

export function clientIp(request: Request): string {
  const cf = request.headers.get('cf-connecting-ip');
  if (cf) return cf.trim();
  const forwarded = request.headers.get('x-forwarded-for') ?? '';
  return forwarded.split(',')[0]?.trim() ?? '';
}

/** Empreinte quotidienne du visiteur. Renouvelée chaque jour : impossible de suivre un visiteur durablement. */
export async function visitorHash(request: Request, pepper: string, now: Date = new Date()): Promise<string> {
  const day = now.toISOString().slice(0, 10);
  const ua = request.headers.get('user-agent') ?? '';
  return hmacSha256Hex(pepper, `${clientIp(request)}|${ua}|${day}`);
}
