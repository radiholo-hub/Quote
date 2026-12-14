// 綠界付款結果通知（ReturnURL）。驗證檢查碼、商店代號、金額後才開通；重複通知不重複開通。
// 部署時需關閉 JWT 驗證（綠界不會帶 Supabase 登入憑證），安全性由 CheckMacValue 保證。
import { createClient } from 'npm:@supabase/supabase-js@2';
import { handleNotify, STAGE_MERCHANT_ID } from '../_shared/ecpay.js';

const env = (k: string, d = '') => Deno.env.get(k) ?? d;

Deno.serve(async (req) => {
  if (req.method !== 'POST') return new Response('0|method', { status: 405 });
  const mode = env('ECPAY_ENV');
  // 正式環境若誤用公開測試商店金鑰，任何人都能偽造通知：直接拒絕
  if ((mode !== 'stage' && mode !== 'prod') || (mode === 'prod' && env('ECPAY_MERCHANT_ID') === STAGE_MERCHANT_ID))
    return new Response('0|not configured', { status: 503 });
  // 綠界送 application/x-www-form-urlencoded；另接受 JSON（伺服器端自動化測試用）。兩者都必須通過檢查碼驗證。
  const raw = await req.text();
  const params: Record<string, string> = {};
  if ((req.headers.get('Content-Type') || '').includes('application/json')) {
    try { for (const [k, v] of Object.entries(JSON.parse(raw) || {})) params[k] = String(v ?? ''); } catch { /* 交給檢查碼驗證拒絕 */ }
  } else {
    for (const [k, v] of new URLSearchParams(raw)) params[k] = v;
  }

  const admin = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  // 每個資料庫操作都檢查 error，失敗就丟出錯誤，讓 handleNotify 回 500、綠界重送
  const must = (r: { error: unknown }, what: string) => { if (r.error) throw new Error(`${what}: ${JSON.stringify(r.error)}`); return r; };
  const db = {
    async getOrder(no: string) {
      const r = must(await admin.from('orders').select('trade_no,email,amount,status,granted_at').eq('trade_no', no).maybeSingle(), 'getOrder');
      return r.data;
    },
    async recordNotify(no: string, p: Record<string, string>) {
      must(await admin.rpc('orders_record_notify', { p_trade_no: no, p_payload: p }), 'recordNotify');
    },
    async setStatus(no: string, from: string, patch: Record<string, unknown>) {
      const r = must(await admin.from('orders').update({ ...patch, updated_at: new Date().toISOString() })
        .eq('trade_no', no).eq('status', from).select('trade_no'), 'setStatus');
      return !!(r.data && r.data.length);
    },
    async grant(email: string, no: string) {
      must(await admin.from('paid_users').upsert({ email, note: `ecpay:${no}` }, { onConflict: 'email', ignoreDuplicates: true }), 'grant');
    },
    async isMember(email: string) {
      const r = must(await admin.from('paid_users').select('email').eq('email', email).maybeSingle(), 'isMember');
      return !!r.data;
    },
    async markGranted(no: string) {
      must(await admin.from('orders').update({ granted_at: new Date().toISOString(), updated_at: new Date().toISOString() })
        .eq('trade_no', no).is('granted_at', null), 'markGranted');
    },
  };
  const r = await handleNotify(params, {
    merchantId: env('ECPAY_MERCHANT_ID'), hashKey: env('ECPAY_HASH_KEY'), hashIV: env('ECPAY_HASH_IV'),
  }, db);
  console.log(JSON.stringify({ ecpay_notify: r.outcome, trade_no: params.MerchantTradeNo || null, rtn: params.RtnCode || null, simulate: params.SimulatePaid || null, error: (r as { error?: string }).error || null }));
  return new Response(r.body, { status: r.status, headers: { 'Content-Type': 'text/plain' } });
});
