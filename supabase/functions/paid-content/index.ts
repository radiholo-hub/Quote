// 付費教材下載（每次即時驗證登入＋付費資格；回應不可快取）
// 文字檔：GET /functions/v1/paid-content?f=<檔名>        Authorization: Bearer <會員登入 token>
// 影片  ：GET ...?f=<影片>&mode=ticket（帶登入 token）→ { url }；<video src=url> 的每個分段請求都重新驗證
// 語音  ：GET ...?f=audio&h=<雜湊>[,…]（帶登入 token）→ { urls, ttl }；只限付費專屬語音清單，網址短效（見 _shared/paid.js）
// 200／206 內容；401 未登入或登入已失效；403 沒有付費資格；404 不在白名單或檔案不存在
import { createClient } from 'npm:@supabase/supabase-js@2';
import { BUCKET, handlePaid } from '../_shared/paid.js';

const env = (k: string, d = '') => Deno.env.get(k) ?? d;
const URL_ = env('SUPABASE_URL');
const SERVICE = env('SUPABASE_SERVICE_ROLE_KEY');
const ALLOWED = env('PAID_ALLOWED_ORIGINS', 'https://radiholo-hub.github.io,https://sr-lis-test.pages.dev')
  .split(',').map((s) => s.trim()).filter(Boolean);
// 票證簽章金鑰：可另設 PAID_TICKET_SECRET；未設定時由伺服器金鑰衍生（不會出現在網頁或回應中）
const SECRET = env('PAID_TICKET_SECRET') || ('derived:' + SERVICE);

const admin = createClient(URL_, SERVICE, { auth: { persistSession: false, autoRefreshToken: false } });

Deno.serve(async (req) => {
  const r = await handlePaid(req, {
    allowed: ALLOWED,
    secret: SECRET,
    publicUrl: URL_,
    getUser: async (jwt: string) => {
      const { data, error } = await admin.auth.getUser(jwt);
      return error || !data?.user ? null : { id: data.user.id };
    },
    check: async (uid: string, sid: string, family: string) => {
      const { data, error } = await admin.rpc('paid_access_check', { p_uid: uid, p_sid: sid, p_family: family });
      if (error) throw new Error('check: ' + error.message);
      return Array.isArray(data) ? data[0] : data;
    },
    download: async (path: string) => {
      const { data, error } = await admin.storage.from(BUCKET).download(path);
      if (error || !data) return null;
      return new Uint8Array(await data.arrayBuffer());
    },
    signUrls: async (paths: string[], ttl: number) => {
      const { data, error } = await admin.storage.from(BUCKET).createSignedUrls(paths, ttl);
      if (error || !Array.isArray(data)) return {};
      const m: Record<string, string> = {};
      for (const d of data) if (d && d.path && d.signedUrl && !d.error) m[d.path] = d.signedUrl;
      return m;
    },
    storageFetch: (path: string, method: string, range: string | null) => {
      const h: Record<string, string> = { Authorization: `Bearer ${SERVICE}`, apikey: SERVICE };
      if (range) h.Range = range;
      return fetch(`${URL_}/storage/v1/object/${BUCKET}/${path}`, { method: 'GET', headers: h });   // HEAD 也用 GET 取得長度，內容不轉送
    },
  });
  // 記錄結果供驗收；不記 Email、不記 token
  console.log(JSON.stringify({ paid_content: r.outcome, f: new URL(req.url).searchParams.get('f'), uid: (r as { uid?: string }).uid ?? null, error: (r as { error?: string }).error ?? null }));
  return r.response;
});
