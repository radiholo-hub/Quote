// node --test supabase/tests/paid_audio.test.mjs
// 付費專屬語音（513 檔，12/27 方案 A）：每次申請即時驗證登入＋付費資格，只接受清單內雜湊，回傳短效網址
import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { handlePaid, AUDIO_TTL_SEC, AUDIO_MAX } from '../functions/_shared/paid.js';
import { PAID_AUDIO } from '../functions/_shared/paid_audio.js';

const ORIGIN = 'https://sr-lis-test.pages.dev';
const b64 = (o) => Buffer.from(JSON.stringify(o)).toString('base64url');
const tok = (sid = 's1') => `${b64({ alg: 'HS256' })}.${b64({ sub: 'u1', session_id: sid })}.sig`;
const LIST = JSON.parse(readFileSync(new URL('../../score-rescue/tools/paid_audio_hashes.json', import.meta.url))).hashes;
const H1 = LIST[0], H2 = LIST[1];

function world() { return { users: { [tok()]: { id: 'u1' } }, sessions: new Set(['u1:s1']), paid: new Set(['u1']), signed: [], present: new Set(LIST.map((h) => 'audio/' + h + '.mp3')) }; }
function deps(w) {
  return {
    allowed: [ORIGIN], secret: 's', publicUrl: 'https://x.supabase.co',
    getUser: async (j) => w.users[j] || null,
    check: async (uid, sid) => ({ session_ok: w.sessions.has(uid + ':' + sid), paid: w.paid.has(uid) }),
    download: async () => null, storageFetch: async () => new Response('no', { status: 400 }),
    signUrls: async (paths, ttl) => { w.signed.push([paths, ttl]); const m = {}; for (const p of paths) if (w.present.has(p)) m[p] = 'https://x.supabase.co/storage/v1/object/sign/paid-content/' + p + '?token=t&ttl=' + ttl; return m; },
  };
}
const req = (q, t = tok()) => new Request('https://x.supabase.co/functions/v1/paid-content?' + q, { headers: { origin: ORIGIN, ...(t ? { authorization: 'Bearer ' + t } : {}) } });

test('清單與前端、部署工具使用的是同一份 513 個雜湊', () => {
  assert.equal(PAID_AUDIO.size, 513);
  assert.equal(LIST.length, 513);
  assert.ok(LIST.every((h) => PAID_AUDIO.has(h)));
  const page = readFileSync(new URL('../../score-rescue/index.html', import.meta.url), 'utf8');
  const m = page.match(/const PAID_AUDIO_LIST='([0-9a-f,]+)';/);
  assert.ok(m, '網頁內有付費語音清單');
  assert.deepEqual(m[1].split(',').sort(), [...LIST].sort());
});

test('付費會員取得短效網址', async () => {
  const w = world();
  const r = await handlePaid(req('f=audio&h=' + H1 + ',' + H2), deps(w));
  assert.equal(r.response.status, 200);
  assert.equal(r.response.headers.get('cache-control'), 'private, no-store, max-age=0');
  const j = await r.response.json();
  assert.deepEqual(Object.keys(j.urls).sort(), [H1, H2].sort());
  assert.equal(j.ttl, AUDIO_TTL_SEC);
  assert.ok(AUDIO_TTL_SEC <= 600, '網址短效（10 分鐘內）');
  assert.deepEqual(w.signed[0][0], ['audio/' + H1 + '.mp3', 'audio/' + H2 + '.mp3']);
});

test('未登入 401、登入失效 401、沒有付費 403，都不簽發網址', async () => {
  for (const [w, t, code] of [[world(), null, 401], [world(), 'bad.' + b64({}) + '.x', 401], [(() => { const w = world(); w.sessions.clear(); return w; })(), tok(), 401], [(() => { const w = world(); w.paid.clear(); return w; })(), tok(), 403]]) {
    const r = await handlePaid(req('f=audio&h=' + H1, t), deps(w));
    assert.equal(r.response.status, code);
    assert.equal(w.signed.length, 0);
  }
});

test('清單外的雜湊、格式錯誤、路徑穿越、太多筆：404，整批不簽發', async () => {
  const bad = ['f=audio&h=0123456789abcd', 'f=audio&h=' + H1 + ',ffffffffffffff', 'f=audio&h=../lesson4.mp4', 'f=audio&h=' + H1.toUpperCase(), 'f=audio&h=', 'f=audio',
    'f=audio&h=' + Array(AUDIO_MAX + 1).fill(H1).join(',')];
  for (const q of bad) {
    const w = world();
    const r = await handlePaid(req(q), deps(w));
    assert.equal(r.response.status, 404, q);
    assert.equal(w.signed.length, 0, q);
  }
});

test('私有桶沒有該檔：404（不改用公開檔）', async () => {
  const w = world(); w.present.clear();
  const r = await handlePaid(req('f=audio&h=' + H1), deps(w));
  assert.equal(r.response.status, 404);
});

test('每次申請都重新查付費資格（撤銷後下一次立即拒絕）', async () => {
  const w = world();
  assert.equal((await handlePaid(req('f=audio&h=' + H1), deps(w))).response.status, 200);
  w.paid.clear();
  assert.equal((await handlePaid(req('f=audio&h=' + H1), deps(w))).response.status, 403);
});
