// 建立綠界訂單：必須登入（Supabase 會員），金額由後端決定，訂單綁定登入帳號。
// 回傳 {action, fields}，前端用表單 POST 到綠界付款頁。
import { createClient } from 'npm:@supabase/supabase-js@2';
import { AIO_URL, PLAN, priceFor, newTradeNo, buildOrderFields } from '../_shared/ecpay.js';

const env = (k: string, d = '') => Deno.env.get(k) ?? d;
// 允許呼叫的網站（不是秘密，直接寫在程式裡）
const ALLOWED = ['https://radiholo-hub.github.io', 'https://sr-lis-test.pages.dev'];
const STAGE_MID = '3002607'; // 綠界公開測試商店，正式環境禁止使用

function cors(origin: string | null) {
  const ok = origin && ALLOWED.includes(origin);
  return { 'Access-Control-Allow-Origin': ok ? origin! : 'null', 'Vary': 'Origin',
           'Access-Control-Allow-Headers': 'authorization, content-type, apikey, x-client-info',
           'Access-Control-Allow-Methods': 'POST, OPTIONS' };
}
const json = (b: unknown, s: number, h: Record<string, string>) =>
  new Response(JSON.stringify(b), { status: s, headers: { ...h, 'Content-Type': 'application/json' } });

Deno.serve(async (req) => {
  const h = cors(req.headers.get('Origin'));
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: h });
  if (req.method !== 'POST') return json({ error: 'method' }, 405, h);

  const mode = env('ECPAY_ENV');
  if (mode !== 'stage' && mode !== 'prod') return json({ error: 'not_configured' }, 503, h);
  if (mode === 'prod' && env('ECPAY_MERCHANT_ID') === STAGE_MID) return json({ error: 'not_configured' }, 503, h);
  const url = env('SUPABASE_URL');
  const jwt = (req.headers.get('Authorization') || '').replace(/^Bearer\s+/i, '');
  const asUser = createClient(url, env('SUPABASE_ANON_KEY'), { global: { headers: { Authorization: `Bearer ${jwt}` } } });
  const { data: u, error: ue } = await asUser.auth.getUser(jwt);
  const email = u?.user?.email?.toLowerCase().trim();
  if (ue || !u?.user || !email) return json({ error: 'login_required' }, 401, h);

  const admin = createClient(url, env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const { data: paid } = await admin.from('paid_users').select('email').eq('email', email).maybeSingle();
  if (paid) return json({ already: true }, 200, h);

  // 付款完成後「返回商店」的網址：只接受允許的網站來源，其他一律不帶
  let clientBackURL: string | undefined;
  try {
    const back = String((await req.clone().json())?.back || '');
    if (back && back.length <= 300 && ALLOWED.includes(new URL(back).origin)) clientBackURL = back;
  } catch { /* 沒有或不是 JSON：不帶返回網址 */ }

  const now = new Date();
  const amount = priceFor(now);               // 前端傳來的金額一律不採用
  const tradeNo = newTradeNo(now);
  const { error: oe } = await admin.from('orders').insert({ trade_no: tradeNo, user_id: u.user.id, email, plan: PLAN.id, amount });
  if (oe) return json({ error: 'order_failed' }, 500, h);

  const fields = await buildOrderFields({
    merchantId: env('ECPAY_MERCHANT_ID'), hashKey: env('ECPAY_HASH_KEY'), hashIV: env('ECPAY_HASH_IV'),
    tradeNo, amount, now,
    returnURL: `${url}/functions/v1/ecpay-notify`,
    clientBackURL,
  });
  return json({ action: mode === 'prod' ? AIO_URL.prod : AIO_URL.stage, fields, tradeNo, amount }, 200, h);
});
