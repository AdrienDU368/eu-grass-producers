// Tests unitaires du Worker — aucune base réelle, aucun réseau.
import test from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';

import { sha256Hex, hmacSha256Hex, signPayload, verifySignedPayload } from '../.test-dist/crypto.js';
import {
  containsEmailOrPhone, enumArray, isDateOnly, isHttpUrl, isSlug,
} from '../.test-dist/validate.js';
import { MemoryRateLimiter, visitorHash } from '../.test-dist/ratelimit.js';
import { validateFeedback, validateSearchLog } from '../.test-dist/forms.js';
import { honeypotTriggered } from '../.test-dist/turnstile.js';
import { validateMagicFields } from '../.test-dist/magic.js';
import { csrfToken, getSession, requireCsrf, OAUTH_STATE_COOKIE, SESSION_COOKIE } from '../.test-dist/auth.js';
import { parseCookies, serializeCookie } from '../.test-dist/http.js';
import worker from '../.test-dist/index.js';

const SECRET = 'test-secret-plus-seize';
const ENV = { SESSION_SECRET: SECRET, ADMIN_GITHUB_ID: '424242', HASH_PEPPER: 'poivre-test-123456' };

test('sha256 et hmac correspondent aux vecteurs connus', async () => {
  assert.equal(await sha256Hex('abc'), 'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad');
  const expected = createHmac('sha256', SECRET).update('message').digest('hex');
  assert.equal(await hmacSha256Hex(SECRET, 'message'), expected);
});

test('signature de charge utile : aller-retour et falsification', async () => {
  const signed = await signPayload(SECRET, 'session', '424242.9999999999');
  assert.equal(await verifySignedPayload(SECRET, 'session', signed), '424242.9999999999');
  assert.equal(await verifySignedPayload(SECRET, 'session', `${signed}x`), null);
  assert.equal(await verifySignedPayload(SECRET, 'autre', signed), null);
});

test('session : valide, expirée, autre compte et altérée', async () => {
  const future = Math.floor(Date.now() / 1000) + 3600;
  const good = await signPayload(SECRET, 'session', `424242.${future}`);
  const okReq = new Request('https://site.example/admin', {
    headers: { cookie: `${SESSION_COOKIE}=${encodeURIComponent(good)}` },
  });
  assert.equal((await getSession(okReq, ENV))?.githubId, '424242');

  const expired = await signPayload(SECRET, 'session', `424242.${future - 7200}`);
  const expReq = new Request('https://site.example/admin', {
    headers: { cookie: `${SESSION_COOKIE}=${encodeURIComponent(expired)}` },
  });
  assert.equal(await getSession(expReq, ENV), null);

  const other = await signPayload(SECRET, 'session', `111.${future}`);
  const otherReq = new Request('https://site.example/admin', {
    headers: { cookie: `${SESSION_COOKIE}=${encodeURIComponent(other)}` },
  });
  assert.equal(await getSession(otherReq, ENV), null);

  const tamperedReq = new Request('https://site.example/admin', {
    headers: { cookie: `${SESSION_COOKIE}=${encodeURIComponent(`${good}00`)}` },
  });
  assert.equal(await getSession(tamperedReq, ENV), null);
});

test('csrf : jeton dérivé accepté, jeton faux refusé', async () => {
  const future = Math.floor(Date.now() / 1000) + 3600;
  const raw = await signPayload(SECRET, 'session', `424242.${future}`);
  const session = { githubId: '424242', raw };
  const token = await csrfToken(ENV, session);
  const goodReq = new Request('https://site.example/admin/api/settings', {
    method: 'POST',
    headers: { 'x-csrf-token': token },
  });
  await requireCsrf(goodReq, ENV, session, {});
  const badReq = new Request('https://site.example/admin/api/settings', {
    method: 'POST',
    headers: { 'x-csrf-token': 'faux' },
  });
  await assert.rejects(() => requireCsrf(badReq, ENV, session, {}));
});

test('cookies : analyse et attributs de sécurité', () => {
  assert.equal(parseCookies('a=1; b=deux%20mots').get('b'), 'deux mots');
  const cookie = serializeCookie(OAUTH_STATE_COOKIE, 'x.y', 600);
  assert.match(cookie, /HttpOnly/);
  assert.match(cookie, /Secure/);
  assert.match(cookie, /SameSite=Lax/);
  assert.match(cookie, /Max-Age=600/);
});

test('limiteur mémoire : plafond puis fenêtre écoulée', () => {
  const limiter = new MemoryRateLimiter(3, 1000);
  assert.equal(limiter.tryAcquire('k', 10_000), true);
  assert.equal(limiter.tryAcquire('k', 10_100), true);
  assert.equal(limiter.tryAcquire('k', 10_200), true);
  assert.equal(limiter.tryAcquire('k', 10_300), false);
  assert.equal(limiter.count('k', 10_300), 3);
  assert.equal(limiter.tryAcquire('k', 11_500), true);
});

test('empreinte visiteur : quotidienne, hexadécimale, sans IP en clair', async () => {
  const req = new Request('https://site.example/api/feedback', {
    headers: { 'cf-connecting-ip': '203.0.113.7', 'user-agent': 'TestAgent' },
  });
  const day1 = await visitorHash(req, ENV.HASH_PEPPER, new Date('2026-01-01T12:00:00Z'));
  const day1b = await visitorHash(req, ENV.HASH_PEPPER, new Date('2026-01-01T23:59:59Z'));
  const day2 = await visitorHash(req, ENV.HASH_PEPPER, new Date('2026-01-02T00:00:01Z'));
  assert.equal(day1, day1b);
  assert.notEqual(day1, day2);
  assert.match(day1, /^[0-9a-f]{64}$/);
  assert.ok(!day1.includes('203.0.113.7'));
});

test('validation des adresses, dates et codes', () => {
  assert.equal(isSlug('ferme-du-nord-2'), true);
  assert.equal(isSlug('Ferme Du Nord'), false);
  assert.equal(isHttpUrl('https://ferme.example/page'), true);
  assert.equal(isHttpUrl('javascript:alert(1)'), false);
  assert.equal(isHttpUrl('ftp://ferme.example'), false);
  assert.equal(isHttpUrl('https://user:pass@ferme.example'), false);
  assert.equal(isDateOnly('2026-02-28'), true);
  assert.equal(isDateOnly('2026-02-30'), false);
  assert.deepEqual(enumArray(['VIANDE', 'VIANDE'], ['VIANDE', 'LAIT'], 10), ['VIANDE']);
  assert.equal(enumArray(['PORC'], ['VIANDE'], 10), null);
  assert.equal(containsEmailOrPhone('écrire à jean@ferme.example'), true);
  assert.equal(containsEmailOrPhone('appeler le 06 12 34 56 78'), true);
  assert.equal(containsEmailOrPhone('bœuf au pâturage'), false);
});

test('feedback : ré-évaluation sans attestation, message trop long, lien non http', () => {
  const base = { kind: 'IDEA', message: 'Une idée.' };
  assert.deepEqual(validateFeedback(base).errors, []);

  const reeval = validateFeedback({ kind: 'REEVALUATION', message: 'Encore une chance.' });
  assert.ok(reeval.errors.some((e) => e.includes('Attestation')));
  assert.deepEqual(
    validateFeedback({ kind: 'REEVALUATION', message: 'Encore.', honor_statement: true }).errors,
    [],
  );

  assert.ok(validateFeedback({ ...base, message: 'x'.repeat(4001) }).errors.length > 0);
  assert.ok(validateFeedback({ ...base, proof_url: 'javascript:alert(1)' }).errors.length > 0);
  assert.ok(validateFeedback({ ...base, kind: 'INCONNU' }).errors.length > 0);
  assert.ok(validateFeedback({ ...base, contact_email: 'pas-un-email' }).errors.length > 0);
});

test('honeypot : champ piège senti, formulaire humain non', () => {
  assert.equal(honeypotTriggered({ website: 'https://spam.example' }), true);
  assert.equal(honeypotTriggered({ website: '' }), false);
  assert.equal(honeypotTriggered({}), false);
});

test('journal de recherche : e-mail ou téléphone omis, jamais stocké', () => {
  assert.equal(validateSearchLog({ query: 'jean@ferme.example' }).omit, true);
  assert.equal(validateSearchLog({ query: '06 12 34 56 78' }).omit, true);
  const clean = validateSearchLog({ query: 'bœuf pâturage Drôme', language: 'fr' });
  assert.equal(clean.omit, false);
  assert.equal(clean.value.query, 'bœuf pâturage Drôme');
  assert.ok(validateSearchLog({ query: 'x'.repeat(201) }).errors.length > 0);
});

test('magic : champs directs appliqués, alimentation jamais directe', () => {
  const ok = validateMagicFields({
    opening_hours: 'Samedi 9 h - 12 h',
    products: ['VIANDE'],
    stock_out_until: '2026-03-01',
    farm_stay: 'YES',
    farm_stay_types: ['GITE'],
    direct_sale: true,
  });
  assert.deepEqual(ok.errors, []);
  assert.equal(ok.direct.direct_sale, 'YES');
  assert.deepEqual(ok.direct.products, ['VIANDE']);
  assert.deepEqual(ok.sensitive, []);

  const diet = validateMagicFields({ diet_details: 'Herbe et foin seulement', products: ['LAIT'] });
  assert.equal(diet.direct.diet_details, undefined);
  assert.deepEqual(diet.sensitive.map((s) => [s.field, s.kind]), [['diet_details', 'DIET_CHANGE']]);

  const email = validateMagicFields({ public_email: 'nouvelle@ferme.example' });
  assert.equal(email.direct.public_email, undefined);
  assert.equal(email.sensitive[0].kind, 'CORRECTION');

  assert.ok(validateMagicFields({ species: ['BOVIN'] }).errors.length > 0);
  assert.ok(validateMagicFields({ products: ['PORC'] }).errors.length > 0);
  assert.ok(validateMagicFields({ stock_out_until: '2026-02-30' }).errors.length > 0);
  assert.ok(validateMagicFields({ farm_stay_types: ['HOTEL'] }).errors.length > 0);
  assert.ok(validateMagicFields({ sales_points: [{ name: 'Marché', url: 'ftp://x.example' }] }).errors.length > 0);
});

test('routeur : santé, redirection admin sans session, feedback sans Turnstile refusé', async () => {
  const env = { DATABASE_URL_WORKER: 'postgresql://u:p@host.example/db' };

  const health = await worker.fetch(new Request('https://site.example/healthz'), env);
  assert.equal(health.status, 200);
  assert.deepEqual(await health.json(), { ok: true });
  assert.match(health.headers.get('content-security-policy') ?? '', /default-src 'none'/);
  assert.equal(health.headers.get('x-content-type-options'), 'nosniff');

  const admin = await worker.fetch(new Request('https://site.example/admin'), env);
  assert.equal(admin.status, 302);
  assert.equal(admin.headers.get('location'), '/admin/login');

  const apiNoSession = await worker.fetch(new Request('https://site.example/admin/api/quotas'), env);
  assert.equal(apiNoSession.status, 401);

  const feedback = await worker.fetch(new Request('https://site.example/api/feedback', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ kind: 'IDEA', message: 'Bonjour' }),
  }), env);
  assert.equal(feedback.status, 403); // aucun TURNSTILE_SECRET_KEY configuré : refus net

  const honeypot = await worker.fetch(new Request('https://site.example/api/feedback', {
    method: 'POST',
    headers: { 'content-type': 'application/json' },
    body: JSON.stringify({ kind: 'IDEA', message: 'Spam', website: 'https://spam.example' }),
  }), env);
  assert.equal(honeypot.status, 200);
  assert.equal((await honeypot.json()).message, 'Merci. Nous vérifions avant toute modification.');
});
