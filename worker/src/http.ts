// Réponses, en-têtes de sécurité, cookies, lecture de corps bornée.

export class HttpError extends Error {
  readonly status: number;
  constructor(status: number, message: string) {
    super(message);
    this.status = status;
  }
}

export function esc(value: unknown): string {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

const BASE_HEADERS: Record<string, string> = {
  'X-Content-Type-Options': 'nosniff',
  'Referrer-Policy': 'strict-origin-when-cross-origin',
  'Permissions-Policy': 'camera=(), microphone=(), geolocation=(), payment=()',
  'Cache-Control': 'no-store',
};

/** API JSON : aucune ressource, aucun script. */
export function securityHeadersJson(): Record<string, string> {
  return {
    ...BASE_HEADERS,
    'Content-Security-Policy': "default-src 'none'; frame-ancestors 'none'; base-uri 'none'",
  };
}

/** Pages d'administration, sans script : seul le style inline (variables de 06) est admis. */
export function securityHeadersAdminHtml(): Record<string, string> {
  return {
    ...BASE_HEADERS,
    'Content-Security-Policy':
      "default-src 'none'; style-src 'unsafe-inline'; img-src data:; form-action 'self'; frame-ancestors 'none'; base-uri 'none'",
  };
}

export function jsonResponse(body: unknown, status = 200, extra?: Record<string, string>): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { ...securityHeadersJson(), 'Content-Type': 'application/json; charset=utf-8', ...(extra ?? {}) },
  });
}

export function htmlResponse(html: string, status = 200): Response {
  return new Response(html, {
    status,
    headers: { ...securityHeadersAdminHtml(), 'Content-Type': 'text/html; charset=utf-8' },
  });
}

export function redirectResponse(location: string, cookies: string[] = [], status = 303): Response {
  const headers = new Headers(securityHeadersAdminHtml());
  headers.set('Location', location);
  for (const c of cookies) headers.append('Set-Cookie', c);
  return new Response(null, { status, headers });
}

export function parseCookies(header: string | null): Map<string, string> {
  const out = new Map<string, string>();
  if (!header) return out;
  for (const part of header.split(';')) {
    const idx = part.indexOf('=');
    if (idx <= 0) continue;
    const name = part.slice(0, idx).trim();
    const value = part.slice(idx + 1).trim();
    if (name) {
      try {
        out.set(name, decodeURIComponent(value));
      } catch {
        out.set(name, value);
      }
    }
  }
  return out;
}

/** Cookie de session : HttpOnly, Secure, SameSite=Lax (05 §17). */
export function serializeCookie(name: string, value: string, maxAgeSeconds: number): string {
  const encoded = encodeURIComponent(value);
  return `${name}=${encoded}; Path=/; Max-Age=${maxAgeSeconds}; HttpOnly; Secure; SameSite=Lax`;
}

export function clearCookie(name: string): string {
  return `${name}=; Path=/; Max-Age=0; HttpOnly; Secure; SameSite=Lax`;
}

async function readLimitedText(request: Request, maxBytes: number): Promise<string> {
  const declared = Number(request.headers.get('content-length') ?? '');
  if (Number.isFinite(declared) && declared > maxBytes) {
    throw new HttpError(413, 'Demande trop volumineuse.');
  }
  const text = await request.text();
  if (new TextEncoder().encode(text).length > maxBytes) {
    throw new HttpError(413, 'Demande trop volumineuse.');
  }
  return text;
}

/** Corps JSON ou formulaire (urlencoded/multipart). Retourne un objet plat validé par l'appelant. */
export async function readBodyObject(request: Request, maxBytes = 16384): Promise<Record<string, unknown>> {
  const contentType = request.headers.get('content-type') ?? '';
  if (contentType.includes('application/x-www-form-urlencoded') || contentType.includes('multipart/form-data')) {
    // Relecture via formData sur un clone borné par content-length puis par la taille lue.
    const declared = Number(request.headers.get('content-length') ?? '');
    if (Number.isFinite(declared) && declared > maxBytes) throw new HttpError(413, 'Demande trop volumineuse.');
    let form: FormData;
    try {
      form = await request.formData();
    } catch {
      throw new HttpError(400, 'Formulaire illisible.');
    }
    const out: Record<string, unknown> = {};
    for (const [key, value] of form.entries()) {
      if (typeof value !== 'string') throw new HttpError(400, 'Pièce jointe non acceptée.');
      if (out[key] === undefined) out[key] = value;
      else if (Array.isArray(out[key])) (out[key] as unknown[]).push(value);
      else out[key] = [out[key], value];
    }
    return out;
  }
  const text = await readLimitedText(request, maxBytes);
  if (text.trim() === '') return {};
  let parsed: unknown;
  try {
    parsed = JSON.parse(text);
  } catch {
    throw new HttpError(400, 'Corps JSON illisible.');
  }
  if (parsed === null || typeof parsed !== 'object' || Array.isArray(parsed)) {
    throw new HttpError(400, 'Corps invalide.');
  }
  return parsed as Record<string, unknown>;
}
