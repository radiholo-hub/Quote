// node --test supabase/tests/paid.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { handlePaid, FILES } from '../functions/_shared/paid.js';

const ORIGIN = 'https://sr-lis-test.pages.dev';
const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
const tok = (sid = 's1') => `${b64({ alg: 'HS256' })}.${b64({ sub: 'u1', session_id: sid })}.sig`;
const BYTES = new TextEncoder().encode('{"items":{}}');

function world() {
  return {
    users: { [tok()]: { id: 'u1' } },
    sessions: new Set(['u1:s1']),
    paid: new Set(['u1']),
    files: { 'listening-paid.json': BYTES },
    calls: [],
  };
}
function deps(w) {
  return {
    allowed: [ORIGIN],
    getUser: async (j) => { w.calls.push('getUser'); return w.users[j] || null; },
    check: async (uid, sid) => { w.calls.push('check'); return { session_ok: w.sessions.has(uid + ':' + sid), paid: w.paid.has(uid) }; },
    download: async (p) => { w.calls.push('download'); return w.files[p] || null; },
  };
}
function req(q = 'f=listening-paid.json', h = {}, method = 'GET') {
  return new Request('https://x.supabase.co/functions/v1/paid-content?' + q, { method, headers: { origin: ORIGIN, ...h } });
}
const auth = (t = tok()) => ({ authorization: 'Bearer ' + t });

function assertNoStore(res) {
  assert.match(res.headers.get('cache-control'), /private/);
  assert.match(res.headers.get('cache-control'), /no-store/);
}

test('paid member gets file, no-store', async () => {
  const w = world();
  const r = await handlePaid(req(undefined, auth()), deps(w));
  assert.equal(r.response.status, 200);
  assert.equal(r.outcome, 'ok');
  assertNoStore(r.response);
  assert.equal(r.response.headers.get('access-control-allow-origin'), ORIGIN);
  assert.equal(await r.response.text(), '{"items":{}}');
});

test('no token → 401, nothing checked or downloaded', async () => {
  const w = world();
  const r = await handlePaid(req(), deps(w));
  assert.equal(r.response.status, 401);
  assertNoStore(r.response);
  assert.deepEqual(w.calls, []);
});

test('forged / expired token → 401', async () => {
  const w = world();
  const r = await handlePaid(req(undefined, auth(tok('zz') + 'x')), deps(w));
  assert.equal(r.response.status, 401);
  assert.ok(!w.calls.includes('download'));
});

test('unpaid member → 403, no download', async () => {
  const w = world(); w.paid.clear();
  const r = await handlePaid(req(undefined, auth()), deps(w));
  assert.equal(r.response.status, 403);
  assertNoStore(r.response);
  assert.ok(!w.calls.includes('download'));
});

test('revoke takes effect on the very next request with the same token', async () => {
  const w = world(); const d = deps(w);
  assert.equal((await handlePaid(req(undefined, auth()), d)).response.status, 200);
  w.paid.delete('u1');
  assert.equal((await handlePaid(req(undefined, auth()), d)).response.status, 403);
  w.paid.add('u1');
  assert.equal((await handlePaid(req(undefined, auth()), d)).response.status, 200);
});

test('logged-out session (token still unexpired) → 401', async () => {
  const w = world(); w.sessions.clear();
  const r = await handlePaid(req(undefined, auth()), deps(w));
  assert.equal(r.response.status, 401);
  assert.equal(r.outcome, 'session_ended');
});

test('only whitelisted files; no path tricks', async () => {
  for (const q of ['f=../lessons/x.json', 'f=constructor', 'f=__proto__', 'f=', 'f=listening-paid.json%00']) {
    const w = world();
    const r = await handlePaid(req(q, auth()), deps(w));
    assert.equal(r.response.status, 404, q);
    assert.deepEqual(w.calls, [], q);
  }
  assert.deepEqual(Object.keys(FILES), ['listening-paid.json']);
});

test('other site origin → 403 and no CORS allow', async () => {
  const w = world();
  const r = await handlePaid(req(undefined, { ...auth(), origin: 'https://evil.example' }), deps(w));
  assert.equal(r.response.status, 403);
  assert.equal(r.response.headers.get('access-control-allow-origin'), null);
});

test('only GET/OPTIONS', async () => {
  const w = world();
  assert.equal((await handlePaid(req(undefined, auth(), 'POST'), deps(w))).response.status, 405);
  const p = await handlePaid(req(undefined, {}, 'OPTIONS'), deps(w));
  assert.equal(p.response.status, 204);
  assert.match(p.response.headers.get('access-control-allow-headers'), /authorization/);
});

test('db failure → 500, never the file', async () => {
  const w = world(); const d = deps(w);
  d.check = async () => { throw new Error('boom'); };
  const r = await handlePaid(req(undefined, auth()), d);
  assert.equal(r.response.status, 500);
  assertNoStore(r.response);
  assert.ok(!w.calls.includes('download'));
});
