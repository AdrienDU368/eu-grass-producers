// Empreintes et signatures (Web Crypto). Aucune clé n'est jamais journalisée.

const enc = new TextEncoder();

function toHex(buf: ArrayBuffer): string {
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('');
}

async function importKey(secret: string, usage: 'sign' | 'verify'): Promise<CryptoKey> {
  return crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, [usage]);
}

export async function sha256Hex(data: string): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', enc.encode(data));
  return toHex(digest);
}

export async function hmacSha256Hex(secret: string, data: string): Promise<string> {
  const key = await importKey(secret, 'sign');
  const sig = await crypto.subtle.sign('HMAC', key, enc.encode(data));
  return toHex(sig);
}

export function randomHex(byteLength = 32): string {
  const bytes = new Uint8Array(byteLength);
  crypto.getRandomValues(bytes);
  return [...bytes].map((b) => b.toString(16).padStart(2, '0')).join('');
}

/** Comparaison à durée constante approximative pour chaînes de même longueur. */
export function safeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let diff = 0;
  for (let i = 0; i < a.length; i++) diff |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return diff === 0;
}

/** Forme `charge utile.signature hex` ; le payload ne contient aucun secret. */
export async function signPayload(secret: string, prefix: string, payload: string): Promise<string> {
  const sig = await hmacSha256Hex(secret, `${prefix}:${payload}`);
  return `${payload}.${sig}`;
}

export async function verifySignedPayload(
  secret: string,
  prefix: string,
  signed: string,
): Promise<string | null> {
  const idx = signed.lastIndexOf('.');
  if (idx <= 0) return null;
  const payload = signed.slice(0, idx);
  const sig = signed.slice(idx + 1);
  const expected = await hmacSha256Hex(secret, `${prefix}:${payload}`);
  return safeEqual(sig, expected) ? payload : null;
}
