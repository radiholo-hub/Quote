// 測試專案限定：多產品／有效期限 端對端驗收（經由真正部署的 ecpay-create／ecpay-notify／paid-content HTTP 端點）
// 臨時把 toeic_90／toeic_365 上架 → 臨時會員 → 90 天購買 → 續購累加 → 升級補差額 → 不能重複升級
// → 付費內容可下載 → 永久方案 → 已永久再買被拒 → 未上架商品被拒 → 清除臨時資料、商品恢復原狀。不寄信，執行後停用。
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
const days = (iso: string | null) => iso ? Math.round((new Date(iso).getTime() - Date.now()) / 864e5) : null;

Deno.serve(async () => {
  if (env('ECPAY_ENV') !== 'stage') return j({ error: 'stage_only' }, 403);
  const url = env('SUPABASE_URL');
  const admin = createClient(url, env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const anon = createClient(url, env('SUPABASE_ANON_KEY'), { auth: { persistSession: false } });
  const email = `ent-probe-${Date.now()}@example.com`;
  const log: Record<string, unknown>[] = [];
  const trades: string[] = [];
  let uid = '';
  const before = (await admin.from('products').select('code,active').in('code', ['toeic_90', 'toeic_365'])).data || [];
  const access = async () => {
    const r = (await admin.from('paid_users').select('permanent,ends_at').eq('email', email).maybeSingle()).data;
    return r ? { permanent: r.permanent, days_left: days(r.ends_at) } : null;
  };
  const notify = async (label: string, no: string, amt: number) => {
    const p: Record<string, string> = { MerchantID: env('ECPAY_MERCHANT_ID'), MerchantTradeNo: no, PaymentDate: '2026/12/19 00:00:00',
      PaymentType: 'Credit_CreditCard', PaymentTypeChargeFee: '0', RtnCode: '1', RtnMsg: '交易成功', SimulatePaid: '0',
      StoreID: '', TradeAmt: String(amt), TradeDate: '2026/12/19 00:00:00', TradeNo: 'P' + Date.now(), CustomField1: '', CustomField2: '', CustomField3: '', CustomField4: '' };
    p.CheckMacValue = await mac(p);
    const r = await fetch(`${url}/functions/v1/ecpay-notify`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(p).toString() });
    const o = (await admin.from('orders').select('status,kind,review,granted_at').eq('trade_no', no).single()).data;
    const row = { label, http: r.status, body: await r.text(), order: o, access: await access() };
    log.push(row); return row;
  };
  try {
    await admin.from('products').update({ active: true }).in('code', ['toeic_90', 'toeic_365']);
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
      log.push({ label, http: r.status, error: b.error ?? null, already: b.already ?? null, kind: b.kind ?? null, amount: b.amount ?? null,
        ItemName: f.ItemName ?? null, TotalAmount: f.TotalAmount ?? null, mac_ok: f.CheckMacValue ? (await mac(f)) === f.CheckMacValue : null });
      return b;
    };
    const a = await create('1_buy_90', { product: 'toeic_90', amount: 1 });
    await notify('2_pay_90', a.tradeNo, a.amount);
    await new Promise((ok) => setTimeout(ok, 1100));
    const b = await create('3_renew_90', { product: 'toeic_90' });
    await notify('4_pay_renew', b.tradeNo, b.amount);
    const c = await create('5_upgrade_to_365', { product: 'toeic_365', upgrade: true });
    await notify('6_pay_upgrade', c.tradeNo, c.amount);
    await create('7_upgrade_again', { product: 'toeic_365', upgrade: true });
    const pc = await fetch(`${url}/functions/v1/paid-content?f=listening-paid.json`, { headers: { Authorization: `Bearer ${token}`, apikey: env('SUPABASE_ANON_KEY') } });
    log.push({ label: '8_paid_content_toeic', http: pc.status });
    await pc.body?.cancel();
    const d = await create('9_buy_permanent', {});
    await notify('10_pay_permanent', d.tradeNo, d.amount);
    await create('11_buy_90_after_permanent', { product: 'toeic_90' });
    await create('12_inactive_product', { product: 'gsat_pass_117' });
    await create('13_bad_product_code', { product: 'TOEIC 90!' });
  } catch (e) {
    log.push({ error: String((e as Error)?.message ?? e) });
  } finally {
    await admin.from('entitlements').delete().eq('email', email);
    if (trades.length) {
      await admin.from('orders').update({ base_order: null }).in('trade_no', trades);
      await admin.from('orders').delete().in('trade_no', trades);
    }
    if (uid) await admin.auth.admin.deleteUser(uid);
    for (const p of before) await admin.from('products').update({ active: p.active }).eq('code', p.code);
    const after = (await admin.from('products').select('code,active').in('code', ['toeic_90', 'toeic_365'])).data;
    log.push({ label: 'CLEANED', orders: trades.length, user_deleted: !!uid, products_restored: JSON.stringify(after) === JSON.stringify(before) || after });
  }
  return j({ log });
});
