import { PAID_AUDIO } from './paid_audio.js';
// 付費教材下載：每一次下載都即時驗證「登入中的會員」＋「目前仍在付費名單」，
// 回應一律 Cache-Control: private, no-store，任何一層快取都不得保存。
// 撤銷付費資格或登出後，下一次請求立即被拒絕。
//
// 兩種檔案：
//   data   （JSON／JS 題目與詳解）：GET ?f=<檔名>，Authorization: Bearer <登入 token>，整份回傳。
//   stream （影片）：<video> 無法帶登入標頭，所以分兩步：
//     1) GET ?f=<影片>&mode=ticket（帶登入 token）→ 取得播放網址（內含簽章票證，綁定會員＋登入工作階段＋檔案）
//     2) <video src=播放網址>：瀏覽器的每一個分段請求（Range）都重新驗證票證＋登入工作階段＋付費名單，
//        通過才從私有儲存桶轉送該段內容（206）。票證本身不是授權：撤銷或登出後，下一個分段請求就被拒絕。

export const FILES = {
  'listening-paid.json': { path: 'listening-paid.json', type: 'application/json; charset=utf-8', kind: 'data', family: 'toeic' },
  // 正式站付費教材（另開 PR；測試專案只放測試用檔案）
  'exams.json': { path: 'exams.json', type: 'application/json; charset=utf-8', kind: 'data', family: 'toeic' },
  'l4.js': { path: 'l4.js', type: 'text/javascript; charset=utf-8', kind: 'data', family: 'toeic' },
  'l5.js': { path: 'l5.js', type: 'text/javascript; charset=utf-8', kind: 'data', family: 'toeic' },
  'l6.js': { path: 'l6.js', type: 'text/javascript; charset=utf-8', kind: 'data', family: 'toeic' },
  'l7.js': { path: 'l7.js', type: 'text/javascript; charset=utf-8', kind: 'data', family: 'toeic' },
  'final.js': { path: 'final.js', type: 'text/javascript; charset=utf-8', kind: 'data', family: 'toeic' },
  // 30 天路線付費題目（146 題重測保留題＋20 篇付費閱讀題，見 score-rescue/tools/split_plan.py；第二批 12/26）
  'plan.json': { path: 'plan.json', type: 'application/json; charset=utf-8', kind: 'data', family: 'toeic' },
  'lesson4.mp4': { path: 'lesson4.mp4', type: 'video/mp4', kind: 'stream', family: 'toeic' },
  'lesson5.mp4': { path: 'lesson5.mp4', type: 'video/mp4', kind: 'stream', family: 'toeic' },
  'lesson6.mp4': { path: 'lesson6.mp4', type: 'video/mp4', kind: 'stream', family: 'toeic' },
  'lesson7.mp4': { path: 'lesson7.mp4', type: 'video/mp4', kind: 'stream', family: 'toeic' },
  // 付費專屬語音（513 檔，12/27 方案 A）：GET ?f=audio&h=<雜湊>[,<雜湊>…]（帶登入 token）→ { urls: {雜湊: 短效網址}, ttl }
  // 每次申請都即時驗證登入＋付費資格；只接受 PAID_AUDIO 清單內的雜湊；網址由私有儲存桶簽發，AUDIO_TTL_SEC 秒後失效
  'audio': { path: 'audio', type: 'application/json; charset=utf-8', kind: 'audio', family: 'toeic' },
};
export const AUDIO_PREFIX = 'audio/';   // 私有儲存桶內的資料夾：paid-content/audio/<雜湊>.mp3
export const AUDIO_TTL_SEC = 300;
export const AUDIO_MAX = 40;
export const BUCKET = 'paid-content';
export const TICKET_TTL_SEC = 6 * 3600;   // 與原本影片簽名網址相同；撤銷不靠過期，而是每個分段請求都即時查名單

export const NO_STORE = {
  'Cache-Control': 'private, no-store, max-age=0',
  'Pragma': 'no-cache',
  'Expires': '0',
  'X-Content-Type-Options': 'nosniff',
};

export function corsHeaders(origin, allowed) {
  const h = { 'Vary': 'Origin, Authorization, Range' };
  if (origin && allowed.includes(origin)) {
    h['Access-Control-Allow-Origin'] = origin;
    h['Access-Control-Allow-Headers'] = 'authorization, apikey, x-client-info, content-type, range';
    h['Access-Control-Allow-Methods'] = 'GET, HEAD, OPTIONS';
    h['Access-Control-Expose-Headers'] = 'content-range, content-length, accept-ranges';
    h['Access-Control-Max-Age'] = '600';
  }
  return h;
}

const enc = new TextEncoder();
const b64u = (u8) => btoa(String.fromCharCode(...u8)).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
const unb64u = (s) => { const p = s.replace(/-/g, '+').replace(/_/g, '/'); return Uint8Array.from(atob(p + '='.repeat((4 - p.length % 4) % 4)), (c) => c.charCodeAt(0)); };

// JWT 的 payload（簽章已由 auth.getUser 在伺服器端驗證過之後才讀）
export function jwtPayload(jwt) {
  try { return JSON.parse(new TextDecoder().decode(unb64u(jwt.split('.')[1]))); } catch { return null; }
}

async function hmac(secret, data) {
  const k = await crypto.subtle.importKey('raw', enc.encode(secret), { name: 'HMAC', hash: 'SHA-256' }, false, ['sign']);
  return new Uint8Array(await crypto.subtle.sign('HMAC', k, enc.encode(data)));
}
function sameBytes(a, b) { if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a[i] ^ b[i]; return d === 0; }

export async function makeTicket(secret, { u, s, f }, now = Date.now()) {
  const body = b64u(enc.encode(JSON.stringify({ u, s, f, e: Math.floor(now / 1000) + TICKET_TTL_SEC })));
  return body + '.' + b64u(await hmac(secret, 'paid-ticket-v1.' + body));
}
export async function readTicket(secret, t, now = Date.now()) {
  if (typeof t !== 'string' || t.length > 1024) return null;
  const [body, sig] = t.split('.');
  if (!body || !sig) return null;
  try {
    if (!sameBytes(unb64u(sig), await hmac(secret, 'paid-ticket-v1.' + body))) return null;
    const p = JSON.parse(new TextDecoder().decode(unb64u(body)));
    if (!p || typeof p.u !== 'string' || typeof p.s !== 'string' || typeof p.f !== 'string' || !(p.e > now / 1000)) return null;
    return p;
  } catch { return null; }
}

/**
 * deps:
 *   allowed, secret, publicUrl
 *   getUser(jwt)              -> { id } | null
 *   check(uid, sessionId, family) -> { session_ok, paid }（family：檔案所屬產品系列，例如 toeic）
 *   download(path)            -> Uint8Array | null
 *   storageFetch(path, method, range) -> Response（私有儲存桶，轉送 Range）
 *   signUrls(paths, ttlSec)   -> { path: 短效網址 }（付費專屬語音；私有儲存桶簽發）
 */
export async function handlePaid(req, deps) {
  const origin = req.headers.get('origin') || '';
  const base = { ...NO_STORE, ...corsHeaders(origin, deps.allowed) };
  const out = (status, body, outcome, extra = {}) => ({
    outcome,
    response: new Response(typeof body === 'string' ? JSON.stringify({ error: body }) : body, {
      status, headers: { 'Content-Type': 'application/json; charset=utf-8', ...base, ...extra },
    }),
  });

  if (req.method === 'OPTIONS') return out(204, null, 'preflight');
  if (req.method !== 'GET' && req.method !== 'HEAD') return out(405, 'method', 'method');
  if (origin && !deps.allowed.includes(origin)) return out(403, 'origin', 'bad_origin');

  const q = new URL(req.url).searchParams;
  const name = q.get('f') || '';
  const file = Object.prototype.hasOwnProperty.call(FILES, name) ? FILES[name] : null;
  if (!file) return out(404, 'not_found', 'bad_file');

  try {
    // ---- 影片分段請求：票證＋即時查名單 ----
    if (q.has('t')) {
      if (file.kind !== 'stream') return out(400, 'bad_request', 'ticket_on_data');
      const tk = await readTicket(deps.secret, q.get('t'));
      if (!tk || tk.f !== name) return out(401, 'login_required', 'bad_ticket');
      const c = await deps.check(tk.u, tk.s, file.family || 'toeic');
      if (!c || !c.session_ok) return { ...out(401, 'login_required', 'session_ended'), uid: tk.u };
      if (!c.paid) return { ...out(403, 'not_paid', 'not_paid'), uid: tk.u };
      const range = req.headers.get('range');
      if (range && !/^bytes=\d*-\d*$/.test(range)) return out(416, 'bad_range', 'bad_range');
      const up = await deps.storageFetch(file.path, req.method, range);
      if (!up || (up.status !== 200 && up.status !== 206)) return { ...out(up && up.status === 416 ? 416 : 500, 'unavailable', 'missing_file'), uid: tk.u };
      const h = { ...base, 'Content-Type': file.type, 'Accept-Ranges': 'bytes' };
      for (const k of ['content-length', 'content-range']) { const v = up.headers.get(k); if (v) h[k] = v; }
      return { outcome: up.status === 206 ? 'stream_part' : 'stream_full', uid: tk.u, response: new Response(req.method === 'HEAD' ? null : up.body, { status: up.status, headers: h }) };
    }

    // ---- 其他請求一律需要登入 token ----
    const auth = req.headers.get('authorization') || '';
    const jwt = auth.startsWith('Bearer ') ? auth.slice(7).trim() : '';
    if (!jwt) return out(401, 'login_required', 'no_token');
    const user = await deps.getUser(jwt);
    if (!user || !user.id) return out(401, 'login_required', 'bad_token');
    const sid = (jwtPayload(jwt) || {}).session_id;
    if (!sid) return out(401, 'login_required', 'no_session_id');
    const c = await deps.check(user.id, sid, file.family || 'toeic');
    if (!c || !c.session_ok) return { ...out(401, 'login_required', 'session_ended'), uid: user.id };
    if (!c.paid) return { ...out(403, 'not_paid', 'not_paid'), uid: user.id };

    if (file.kind === 'audio') {
      const hs = (q.get('h') || '').split(',').filter(Boolean);
      if (!hs.length || hs.length > AUDIO_MAX || hs.some((h) => !/^[0-9a-f]{10,16}$/.test(h) || !PAID_AUDIO.has(h))) return { ...out(404, 'not_found', 'bad_audio'), uid: user.id };
      if (!deps.signUrls) return { ...out(500, 'server_error', 'no_signer'), uid: user.id };
      const signed = await deps.signUrls(hs.map((h) => AUDIO_PREFIX + h + '.mp3'), AUDIO_TTL_SEC);
      const urls = {};
      for (const h of hs) { const u = signed && signed[AUDIO_PREFIX + h + '.mp3']; if (u) urls[h] = u; }
      if (!Object.keys(urls).length) return { ...out(404, 'unavailable', 'missing_file'), uid: user.id };
      return { ...out(200, enc.encode(JSON.stringify({ urls, ttl: AUDIO_TTL_SEC })), 'audio_urls'), uid: user.id };
    }
    if (file.kind === 'stream') {
      if (q.get('mode') !== 'ticket') return out(400, 'use_ticket', 'stream_without_ticket');
      const t = await makeTicket(deps.secret, { u: user.id, s: sid, f: name });
      const url = `${deps.publicUrl}/functions/v1/paid-content?f=${encodeURIComponent(name)}&t=${t}`;
      return { ...out(200, enc.encode(JSON.stringify({ url })), 'ticket'), uid: user.id };
    }
    const bytes = await deps.download(file.path);
    if (!bytes) return { ...out(404, 'unavailable', 'missing_file'), uid: user.id };
    return { ...out(200, req.method === 'HEAD' ? null : bytes, 'ok', { 'Content-Type': file.type }), uid: user.id };
  } catch (e) {
    return { ...out(500, 'server_error', 'error'), error: String(e?.message || e) };
  }
}
