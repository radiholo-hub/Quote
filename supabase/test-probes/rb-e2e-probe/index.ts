// 測試專案限定：回滾後（#108 狀態）的端對端驗收。經由實際部署的 ecpay-create（#108 版）／ecpay-notify／paid-content HTTP 端點：
// 臨時會員 → 建單（永久 499）→ 付款開通（寫入 paid_users 資料表）→ 教材存取 → 再建單（已是會員）
// → 回滾前建立、回滾後才付款的期間制訂單 RBW1 → 不自動開永久、標記 needs_manual。
// 臨時會員保留到前滾驗收後再清除（用來確認回滾期間新增的會員會被前滾轉入）。
import { createClient } from 'npm:@supabase/supabase-js@2';
const env = (k: string) => Deno.env.get(k) ?? '';
const j = (b: unknown, s = 200) => new Response(JSON.stringify(b, null, 1), { status: s, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
const enc = (s: string) => encodeURIComponent(s).replace(/%20/g, '+').replace(/~/g, '%7e').replace(/'/g, '%27');
async function mac(p: Record<string, string>) {
  const keys = Object.keys(p).filter((k) => k !== 'CheckMacValue').sort((a, b) => a.toLowerCase() < b.toLowerCase() ? -1 : 1);
  const raw = `HashKey=${env('ECPAY_HASH_KEY')}&` + keys.map((k) => `${k}=${p[k]}`).join('&') + `&HashIV=${env('ECPAY_HASH_IV')}`;
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(enc(raw).toLowerCase()));
  return [...new Uint8Array(h)].map((b) => b.toString(16).padStart(2, '0')).join('').toUpperCase();
}

Deno.serve(async () => {
  if (env('ECPAY_ENV') !== 'stage') return j({ error: 'stage_only' }, 403);
  const url = env('SUPABASE_URL');
  const admin = createClient(url, env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const anon = createClient(url, env('SUPABASE_ANON_KEY'), { auth: { persistSession: false } });
  const email = `rb-e2e-${Date.now()}@example.com`;
  const log: Record<string, unknown>[] = [];
  const member = async (e: string) => !!(await admin.from('paid_users').select('email').eq('email', e).maybeSingle()).data;
  const notify = async (label: string, no: string, amt: number, who: string) => {
    const p: Record<string, string> = { MerchantID: env('ECPAY_MERCHANT_ID'), MerchantTradeNo: no, PaymentDate: '2026/12/21 00:00:00',
      PaymentType: 'Credit_CreditCard', PaymentTypeChargeFee: '0', RtnCode: '1', RtnMsg: '交易成功', SimulatePaid: '0',
      StoreID: '', TradeAmt: String(amt), TradeDate: '2026/12/21 00:00:00', TradeNo: 'P' + Date.now(), CustomField1: '', CustomField2: '', CustomField3: '', CustomField4: '' };
    p.CheckMacValue = await mac(p);
    const r = await fetch(`${url}/functions/v1/ecpay-notify`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(p).toString() });
    const o = (await admin.from('orders').select('status,review,granted_at').eq('trade_no', no).single()).data;
    log.push({ label, http: r.status, body: await r.text(), order: o, member: await member(who) });
  };
  try {
    const cu = await admin.auth.admin.createUser({ email, email_confirm: true });
    if (cu.error) throw new Error('createUser ' + cu.error.message);
    const gl = await admin.auth.admin.generateLink({ type: 'magiclink', email });
    const v = await anon.auth.verifyOtp({ type: 'magiclink', token_hash: gl.data!.properties.hashed_token });
    if (v.error || !v.data.session) throw new Error('verifyOtp');
    const token = v.data.session.access_token;
    const create = async (label: string) => {
      const r = await fetch(`${url}/functions/v1/ecpay-create`, { method: 'POST',
        headers: { Authorization: `Bearer ${token}`, apikey: env('SUPABASE_ANON_KEY'), 'Content-Type': 'application/json', Origin: 'https://sr-lis-test.pages.dev' },
        body: JSON.stringify({ amount: 1 }) });
      const b = await r.json(); const f = b.fields || {};
      log.push({ label, http: r.status, already: b.already ?? null, amount: b.amount ?? null, tradeNo: b.tradeNo ?? null,
                 ItemName: f.ItemName ?? null, mac_ok: f.CheckMacValue ? (await mac(f)) === f.CheckMacValue : null });
      return b;
    };
    const before = await fetch(`${url}/functions/v1/paid-content?f=listening-paid.json`, { headers: { Authorization: `Bearer ${token}`, apikey: env('SUPABASE_ANON_KEY') } });
    log.push({ label: '0_material_before_pay', http: before.status }); await before.body?.cancel();
    const a = await create('1_create');
    await notify('2_pay', a.tradeNo, a.amount, email);
    const pc = await fetch(`${url}/functions/v1/paid-content?f=listening-paid.json`, { headers: { Authorization: `Bearer ${token}`, apikey: env('SUPABASE_ANON_KEY') } });
    log.push({ label: '3_material_after_pay', http: pc.status }); await pc.body?.cancel();
    await create('4_create_again');
    await notify('5_pay_pre_rollback_period_order_RBW1', 'RBW1', 399, 'rb-pending@test.local');
    log.push({ label: 'KEEP', email, tradeNo: a.tradeNo, note: '臨時會員保留到前滾驗收後清除' });
  } catch (e) { log.push({ error: String((e as Error)?.message ?? e) }); }
  return j({ log });
});
