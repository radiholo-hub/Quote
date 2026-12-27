// 建立綠界訂單：必須登入（Supabase 會員）。商品由前端指定（body.product、body.upgrade），金額由資料庫 order_quote 決定，訂單綁定登入帳號。
// 回傳 {action, fields}，前端用表單 POST 到綠界付款頁。核心邏輯在 _shared/ecpay.js handleCreate（有單元測試）。
import { createClient } from 'npm:@supabase/supabase-js@2';
import { handleCreate } from '../_shared/ecpay.js';

const env = (k: string, d = '') => Deno.env.get(k) ?? d;
// 允許呼叫的網站（不是秘密）。預設＝正式網站與測試站主網址；測試專案可用 ECPAY_ALLOWED_ORIGINS（逗號分隔）另加 Preview 網址。
const ALLOWED = env('ECPAY_ALLOWED_ORIGINS', 'https://radiholo-hub.github.io,https://sr-lis-test.pages.dev')
  .split(',').map((s) => s.trim()).filter(Boolean);

function cors(origin: string | null) {
  const ok = origin && ALLOWED.includes(origin);
  return { 'Access-Control-Allow-Origin': ok ? origin! : 'null', 'Vary': 'Origin',
           'Access-Control-Allow-Headers': 'authorization, content-type, apikey, x-client-info',
           'Access-Control-Allow-Methods': 'POST, OPTIONS' };
}
const json = (b: unknown, s: number, h: Record<string, string>) =>
  new Response(JSON.stringify(b), { status: s, headers: { ...h, 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });

Deno.serve(async (req) => {
  const h = cors(req.headers.get('Origin'));
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: h });
  if (req.method !== 'POST') return json({ error: 'method' }, 405, h);

  const url = env('SUPABASE_URL');
  const jwt = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
  let body: Record<string, unknown> = {};
  try { body = (await req.json()) || {}; } catch { /* 沒有內容 */ }
  const admin = createClient(url, env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });

  const r = await handleCreate({ jwt, body }, {
    mode: env('ECPAY_ENV'), merchantId: env('ECPAY_MERCHANT_ID'), hashKey: env('ECPAY_HASH_KEY'), hashIV: env('ECPAY_HASH_IV'),
    allowed: ALLOWED, returnURL: `${url}/functions/v1/ecpay-notify`,
  }, {
    getUser: async (t: string) => {
      const { data, error } = await admin.auth.getUser(t);
      return error || !data?.user ? null : { id: data.user.id, email: data.user.email };
    },
    // 報價（金額、訂單類型、是否已購買）一律由資料庫函式 order_quote 決定；查詢失敗 → 停止建單
    quote: async (email: string, product: string, upgrade: boolean) => {
      const { data, error } = await admin.rpc('order_quote', { p_email: email, p_product: product, p_upgrade: upgrade });
      if (error) throw new Error('order_quote: ' + error.message);
      return Array.isArray(data) ? data[0] : data;
    },
    insertOrder: async (row: Record<string, unknown>) => {
      const { error } = await admin.from('orders').insert(row);
      if (error) throw new Error('orders: ' + error.message);
    },
  });
  console.log(JSON.stringify({ ecpay_create: (r as { outcome?: string }).outcome ?? r.status, error: (r as { error?: string }).error ?? null }));
  return json(r.body, r.status, h);
});
