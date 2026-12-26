// node --test supabase/tests/paid.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { handlePaid, FILES, makeTicket, readTicket, TICKET_TTL_SEC } from '../functions/_shared/paid.js';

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
    secret: 'test-secret', publicUrl: 'https://x.supabase.co',
    storageFetch: async (p, m, range) => {
      w.calls.push('storage:' + (range || 'full'));
      const all = w.files[p]; if (!all) return new Response('no', { status: 400 });
      if (!range) return new Response(all, { status: 200, headers: { 'content-length': String(all.length) } });
      const [a, b] = range.slice(6).split('-'); const s = Number(a || 0), e = Math.min(b ? Number(b) : all.length - 1, all.length - 1);
      return new Response(all.slice(s, e + 1), { status: 206, headers: { 'content-length': String(e - s + 1), 'content-range': `bytes ${s}-${e}/${all.length}` } });
    },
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
  assert.ok(Object.values(FILES).every((f) => /^[a-z0-9.-]+$/.test(f.path)));
});

test('other site origin → 403 and no CORS allow', async () => {
  const w = world();
  const r = await handlePaid(req(undefined, { ...auth(), origin: 'https://evil.example' }), deps(w));
  assert.equal(r.response.status, 403);
  assert.equal(r.response.headers.get('access-control-allow-origin'), null);
});

test('only GET/HEAD/OPTIONS', async () => {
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

// ---------- 影片：票證＋分段請求 ----------
const VIDEO = new Uint8Array(1000).map((_, i) => i % 251);
function vworld() { const w = world(); w.files['lesson4.mp4'] = VIDEO; return w; }
async function getTicketUrl(w, d) {
  const r = await handlePaid(req('f=lesson4.mp4&mode=ticket', auth()), d);
  assert.equal(r.response.status, 200);
  assertNoStore(r.response);
  return (await r.response.json()).url;
}
const vreq = (url, h = {}) => new Request(url, { headers: h });   // <video> 不帶 Origin、不帶登入標頭

test('video: paid member gets ticket URL; Range request → 206 slice, no-store', async () => {
  const w = vworld(); const d = deps(w);
  const url = await getTicketUrl(w, d);
  assert.match(url, /^https:\/\/x\.supabase\.co\/functions\/v1\/paid-content\?f=lesson4\.mp4&t=/);
  const r = await handlePaid(vreq(url, { range: 'bytes=100-199' }), d);
  assert.equal(r.response.status, 206);
  assertNoStore(r.response);
  assert.equal(r.response.headers.get('content-range'), 'bytes 100-199/1000');
  assert.equal(r.response.headers.get('accept-ranges'), 'bytes');
  assert.equal(r.response.headers.get('content-type'), 'video/mp4');
  assert.deepEqual(new Uint8Array(await r.response.arrayBuffer()), VIDEO.slice(100, 200));
  const full = await handlePaid(vreq(url), d);
  assert.equal(full.response.status, 200);
  assert.equal((await full.response.arrayBuffer()).byteLength, 1000);
});

test('video: revoke stops the very next Range request with the same URL', async () => {
  const w = vworld(); const d = deps(w);
  const url = await getTicketUrl(w, d);
  assert.equal((await handlePaid(vreq(url, { range: 'bytes=0-99' }), d)).response.status, 206);
  w.paid.delete('u1');
  const r = await handlePaid(vreq(url, { range: 'bytes=100-199' }), d);
  assert.equal(r.response.status, 403);
  assert.ok(!w.calls.includes('storage:bytes=100-199'));
  w.paid.add('u1');
  assert.equal((await handlePaid(vreq(url, { range: 'bytes=100-199' }), d)).response.status, 206);
});

test('video: logout kills existing playback URL', async () => {
  const w = vworld(); const d = deps(w);
  const url = await getTicketUrl(w, d);
  w.sessions.clear();
  assert.equal((await handlePaid(vreq(url, { range: 'bytes=0-9' }), d)).response.status, 401);
});

test('video: unpaid cannot get a ticket; no ticket → no stream', async () => {
  const w = vworld(); w.paid.clear(); const d = deps(w);
  assert.equal((await handlePaid(req('f=lesson4.mp4&mode=ticket', auth()), d)).response.status, 403);
  assert.equal((await handlePaid(vreq('https://x.supabase.co/functions/v1/paid-content?f=lesson4.mp4'), d)).response.status, 401);
  w.paid.add('u1');
  assert.equal((await handlePaid(req('f=lesson4.mp4', auth()), d)).response.status, 400);   // 影片不能整份用 token 下載
});

test('video: forged, tampered, expired, other-file tickets rejected', async () => {
  const w = vworld(); w.files['lesson5.mp4'] = VIDEO; const d = deps(w);
  const url = await getTicketUrl(w, d);
  const t = new URL(url).searchParams.get('t');
  const bad = [
    t.slice(0, -2) + (t.endsWith('AA') ? 'BB' : 'AA'),
    'x.' + t.split('.')[1],
    await makeTicket('other-secret', { u: 'u1', s: 's1', f: 'lesson4.mp4' }),
    await makeTicket('test-secret', { u: 'u1', s: 's1', f: 'lesson4.mp4' }, Date.now() - (TICKET_TTL_SEC + 5) * 1000),
  ];
  for (const b of bad) assert.equal((await handlePaid(vreq(`https://x.supabase.co/functions/v1/paid-content?f=lesson4.mp4&t=${b}`), d)).response.status, 401, b);
  // 用第 4 課的票證拿第 5 課
  assert.equal((await handlePaid(vreq(`https://x.supabase.co/functions/v1/paid-content?f=lesson5.mp4&t=${t}`), d)).response.status, 401);
  // 票證不能拿來下載文字檔
  assert.equal((await handlePaid(vreq(`https://x.supabase.co/functions/v1/paid-content?f=listening-paid.json&t=${t}`), d)).response.status, 400);
  assert.equal(await readTicket('test-secret', t) !== null, true);
});

test('video: malformed Range → 416, no storage call', async () => {
  const w = vworld(); const d = deps(w);
  const url = await getTicketUrl(w, d);
  const r = await handlePaid(vreq(url, { range: 'bytes=0-1,5-9' }), d);
  assert.equal(r.response.status, 416);
  assert.ok(!w.calls.some((c) => c.startsWith('storage:')));
});

// 12/18：權限檢查帶入檔案所屬的產品系列（多益、學測資格各自獨立）
test('access check receives the file family (toeic) for data and stream requests', async () => {
  const w = world(); const fams = [];
  const d = deps(w); const orig = d.check;
  d.check = async (uid, sid, fam) => { fams.push(fam); return orig(uid, sid); };
  await handlePaid(req(undefined, auth()), d);
  w.files['lesson4.mp4'] = BYTES;
  const t = await handlePaid(req('f=lesson4.mp4&mode=ticket', auth()), d);
  const url = new URL(JSON.parse(await t.response.text()).url);
  await handlePaid(req(url.search.slice(1), { range: 'bytes=0-3' }), d);
  assert.deepEqual(fams, ['toeic', 'toeic', 'toeic']);
  for (const [k, f] of Object.entries(FILES)) assert.equal(f.family, 'toeic', k);
});

// 第二批（12/26）：30 天路線付費題目 plan.json 走同一套檢查
test('plan.json: whitelisted data file; 401 without login, 403 unpaid / expired / refunded, 200 paid, no-store', async () => {
  assert.deepEqual(FILES['plan.json'], { path: 'plan.json', type: 'application/json; charset=utf-8', kind: 'data', family: 'toeic' });
  const PLAN = new TextEncoder().encode('{"v":1,"rows":{},"reading":{}}');
  const w = world(); w.files['plan.json'] = PLAN;
  let r = await handlePaid(req('f=plan.json'), deps(w));
  assert.equal(r.response.status, 401);
  assert.ok(!w.calls.includes('download'));
  w.paid.delete('u1');   // 未付款、已到期或已退款：paid_access_check 回 paid=false
  r = await handlePaid(req('f=plan.json', auth()), deps(w));
  assert.equal(r.response.status, 403);
  assert.ok(!w.calls.includes('download'));
  w.paid.add('u1');
  r = await handlePaid(req('f=plan.json', auth()), deps(w));
  assert.equal(r.response.status, 200);
  assertNoStore(r.response);
  assert.match(r.response.headers.get('content-type'), /application\/json/);
  assert.equal(await r.response.text(), '{"v":1,"rows":{},"reading":{}}');
  w.sessions.clear();   // 登出：同一個 token 也立即 401
  r = await handlePaid(req('f=plan.json', auth()), deps(w));
  assert.equal(r.response.status, 401);
});

test('plan.json is data only: no video ticket, no Range streaming', async () => {
  const w = world(); w.files['plan.json'] = new TextEncoder().encode('{}');
  let r = await handlePaid(req('f=plan.json&t=x'), deps(w));
  assert.equal(r.response.status, 400);
  r = await handlePaid(req('f=plan.json&mode=ticket', auth()), deps(w));
  assert.equal(r.response.status, 200);
  assert.equal(await r.response.text(), '{}');   // 一般資料檔，不發影片票證
});
