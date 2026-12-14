// 測試環境診斷：向綠界查詢訂單實際狀態（QueryTradeInfo/V5）。只讀，不改任何資料。
// 只在 ECPAY_ENV=stage 運作，而且只能查我們自己 orders 表裡存在的訂單編號。
import { createClient } from 'npm:@supabase/supabase-js@2';
import { checkMac, verifyMac } from '../_shared/ecpay.js';

const env = (k: string, d = '') => Deno.env.get(k) ?? d;
const json = (b: unknown, s = 200) => new Response(JSON.stringify(b), { status: s, headers: { 'Content-Type': 'application/json' } });

Deno.serve(async (req) => {
  if (env('ECPAY_ENV') !== 'stage') return json({ error: 'stage_only' }, 403);
  if (req.method !== 'POST') return json({ error: 'method' }, 405);
  let tradeNo = '';
  try { tradeNo = String((await req.json()).trade_no || ''); } catch { /* */ }
  if (!/^[A-Za-z0-9]{1,20}$/.test(tradeNo)) return json({ error: 'bad_trade_no' }, 400);

  const admin = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const { data: order, error } = await admin.from('orders').select('trade_no').eq('trade_no', tradeNo).maybeSingle();
  if (error) return json({ error: 'db' }, 500);
  if (!order) return json({ error: 'not_our_order' }, 404);

  const key = env('ECPAY_HASH_KEY'), iv = env('ECPAY_HASH_IV');
  const p: Record<string, string> = { MerchantID: env('ECPAY_MERCHANT_ID'), MerchantTradeNo: tradeNo, TimeStamp: String(Math.floor(Date.now() / 1000)) };
  p.CheckMacValue = await checkMac(p, key, iv);
  const res = await fetch('https://payment-stage.ecpay.com.tw/Cashier/QueryTradeInfo/V5', {
    method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(p).toString(),
  });
  const text = await res.text();
  const out: Record<string, string> = {};
  for (const [k, v] of new URLSearchParams(text)) out[k] = v;
  const macOk = out.CheckMacValue ? await verifyMac(out, key, iv) : null;
  delete out.CheckMacValue;
  return json({ http: res.status, mac_ok: macOk, result: out, raw_if_unparsed: Object.keys(out).length ? undefined : text.slice(0, 300) });
});
