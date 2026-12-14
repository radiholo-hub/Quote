// 付費教材下載：每一次下載都即時驗證「登入中的會員」＋「目前仍在付費名單」，
// 回應一律 Cache-Control: private, no-store，任何一層快取都不得保存。
// 撤銷付費資格或登出後，下一次請求立即被拒絕。

// 可下載的檔案（白名單）。key＝網頁要的檔名，value＝私有儲存桶內的路徑。
// 正式站的 10 份講義會在另開的 PR 中加入，這裡先只有聽力詳解。
export const FILES = {
  'listening-paid.json': { path: 'listening-paid.json', type: 'application/json; charset=utf-8' },
};
export const BUCKET = 'paid-content';

export const NO_STORE = {
  'Cache-Control': 'private, no-store, max-age=0',
  'Pragma': 'no-cache',
  'Expires': '0',
  'X-Content-Type-Options': 'nosniff',
};

export function corsHeaders(origin, allowed) {
  const h = { 'Vary': 'Origin, Authorization' };
  if (origin && allowed.includes(origin)) {
    h['Access-Control-Allow-Origin'] = origin;
    h['Access-Control-Allow-Headers'] = 'authorization, apikey, x-client-info, content-type';
    h['Access-Control-Allow-Methods'] = 'GET, OPTIONS';
    h['Access-Control-Max-Age'] = '600';
  }
  return h;
}

// JWT 的 payload（簽章已由 auth.getUser 在伺服器端驗證過之後才讀）
export function jwtPayload(jwt) {
  try {
    const p = jwt.split('.')[1].replace(/-/g, '+').replace(/_/g, '/');
    return JSON.parse(atob(p + '='.repeat((4 - p.length % 4) % 4)));
  } catch { return null; }
}

/**
 * deps:
 *   getUser(jwt)            -> { id } | null       （向 Auth 伺服器驗證 token；失效或偽造回 null）
 *   check(uid, sessionId)   -> { session_ok, paid } （資料庫即時查詢：登入工作階段仍有效、Email 仍在付費名單）
 *   download(path)          -> Uint8Array | null
 *   allowed                 -> 允許的網站來源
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
  if (req.method !== 'GET') return out(405, 'method', 'method');
  if (origin && !deps.allowed.includes(origin)) return out(403, 'origin', 'bad_origin');

  const name = new URL(req.url).searchParams.get('f') || '';
  const file = Object.prototype.hasOwnProperty.call(FILES, name) ? FILES[name] : null;
  if (!file) return out(404, 'not_found', 'bad_file');

  const auth = req.headers.get('authorization') || '';
  const jwt = auth.startsWith('Bearer ') ? auth.slice(7).trim() : '';
  if (!jwt) return out(401, 'login_required', 'no_token');

  try {
    const user = await deps.getUser(jwt);
    if (!user || !user.id) return out(401, 'login_required', 'bad_token');
    const sid = (jwtPayload(jwt) || {}).session_id;
    if (!sid) return out(401, 'login_required', 'no_session_id');
    const c = await deps.check(user.id, sid);
    if (!c || !c.session_ok) return { ...out(401, 'login_required', 'session_ended'), uid: user.id };
    if (!c.paid) return { ...out(403, 'not_paid', 'not_paid'), uid: user.id };
    const bytes = await deps.download(file.path);
    if (!bytes) return out(500, 'unavailable', 'missing_file');
    const r = out(200, bytes, 'ok', { 'Content-Type': file.type });
    return { ...r, uid: user.id };
  } catch (e) {
    return { ...out(500, 'server_error', 'error'), error: String(e?.message || e) };
  }
}
