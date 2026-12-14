// 測試專案限定：綠界建單＋付款通知 端對端驗收（經由真正部署的 ecpay-create／ecpay-notify HTTP 端點）
// 臨時會員 → 真實登入 token → 建單（檢查付款方式、返回網址、金額）→ ATM 取號 → 付款失敗 → 付款成功開通
// → 已付費再建單被拒 → 重複付款標記待退款 → 已退款訂單重送通知不恢復 → 清除所有臨時資料。不寄信，執行後停用。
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
  const email = `ecpay-probe-${Date.now()}@example.com`;
  const log: Record<string, unknown>[] = [];
  const trades: string[] = [];
  let uid = '';
  const order = async (no: string) => (await admin.from('orders').select('status,notify_count,review,granted_at,rtn_code').eq('trade_no', no).single()).data;
  const member = async () => !!(await admin.from('paid_users').select('email').eq('email', email).maybeSingle()).data;
  const notify = async (label: string, no: string, over: Record<string, string>) => {
    const p: Record<string, string> = { MerchantID: env('ECPAY_MERCHANT_ID'), MerchantTradeNo: no, PaymentDate: '2026/12/15 00:00:00',
      PaymentType: 'Credit_CreditCard', PaymentTypeChargeFee: '0', RtnCode: '1', RtnMsg: '交易成功', SimulatePaid: '0',
      StoreID: '', TradeAmt: '499', TradeDate: '2026/12/15 00:00:00', TradeNo: 'P' + Date.now(), CustomField1: '', CustomField2: '', CustomField3: '', CustomField4: '', ...over };
    p.CheckMacValue = over.CheckMacValue ?? await mac(p);
    const r = await fetch(`${url}/functions/v1/ecpay-notify`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(p).toString() });
    const row = { label, http: r.status, body: await r.text(), order: await order(no), member: await member() };
    log.push(row); return row;
  };
  try {
    const cu = await admin.auth.admin.createUser({ email, email_confirm: true });
    if (cu.error) throw new Error('createUser ' + cu.error.message);
    uid = cu.data.user.id;
    const gl = await admin.auth.admin.generateLink({ type: 'magiclink', email });
    if (gl.error) throw new Error('generateLink ' + gl.error.message);
    const v = await anon.auth.verifyOtp({ type: 'magiclink', token_hash: gl.data.properties.hashed_token });
    if (v.error || !v.data.session) throw new Error('verifyOtp');
    const token = v.data.session.access_token;
    const create = async (label: string, body: Record<string, unknown>) => {
      const r = await fetch(`${url}/functions/v1/ecpay-create`, { method: 'POST',
        headers: { Authorization: `Bearer ${token}`, apikey: env('SUPABASE_ANON_KEY'), 'Content-Type': 'application/json', Origin: 'https://sr-lis-test.pages.dev' },
        body: JSON.stringify(body) });
      const b = await r.json();
      if (b.tradeNo) trades.push(b.tradeNo);
      const f = b.fields || {};
      log.push({ label, http: r.status, already: b.already ?? null, amount: b.amount ?? null, tradeNo: b.tradeNo ?? null,
        ItemName: f.ItemName ?? null, ChoosePayment: f.ChoosePayment ?? null, IgnorePayment: f.IgnorePayment ?? null, ClientBackURL: f.ClientBackURL ?? null,
        action: b.action ?? null, mac_ok: f.CheckMacValue ? (await mac(f)) === f.CheckMacValue : null });
      return b;
    };
    const a = await create('1_create_unpaid', { amount: 1, back: 'https://sr-lis-test.pages.dev/pay-test/?pay=back' });
    const b = await create('2_create_second_pending', { back: 'https://evil.example/x' });
    await notify('3_atm_virtual_account_issued', a.tradeNo, { RtnCode: '2', RtnMsg: 'Get VirtualAccount Succeeded', PaymentType: 'ATM_TAISHIN' });
    await notify('4_order_b_failed', b.tradeNo, { RtnCode: '10100058', RtnMsg: '付款失敗' });
    await notify('5_order_a_paid', a.tradeNo, {});
    await notify('6_order_a_duplicate_notify', a.tradeNo, {});
    await create('7_create_after_paid', {});
    await notify('8_order_b_paid_too_duplicate_payment', b.tradeNo, {});
    // 退款：老師在綠界後台退款後，用 orders_mark_refunded（SQL Editor）。這裡用同樣的資料變更模擬，確認重送不恢復。
    await admin.from('orders').update({ status: 'refunded', refunded_at: new Date().toISOString() }).in('trade_no', [a.tradeNo, b.tradeNo]);
    await admin.from('paid_users').delete().eq('email', email);
    await notify('9_refunded_then_ecpay_resends', a.tradeNo, {});
    await notify('10_forged_mac', a.tradeNo, { CheckMacValue: 'X' });
  } catch (e) {
    log.push({ error: String((e as Error)?.message ?? e) });
  } finally {
    if (trades.length) await admin.from('orders').delete().in('trade_no', trades);
    await admin.from('paid_users').delete().eq('email', email);
    if (uid) await admin.auth.admin.deleteUser(uid);
    log.push({ label: 'CLEANED', orders: trades.length, user_deleted: !!uid });
  }
  return j({ log });
});
