// 測試專案限定：多產品／有效期限 端對端驗收（第二輪，2026-12-21）。經由實際部署的 ecpay-create（新版）／ecpay-notify／
// paid-content（新版，權限檢查帶產品系列）／entitlement-remind HTTP 端點：
// 臨時上架 toeic_90／toeic_180 → 臨時會員 → 買 90 天（399）→ 付款 → 教材（資料檔、影片票證、分段串流）
// → 升級 180 天（補 300）且付款前商品天數被改 → 仍依建單快照開通 → 不能再升級 → 續購 90 天
// → 期間制上架時買永久方案被拒 → 未上架商品被拒 → 提醒函式沒有密語被拒。
// 臨時會員與訂單留給 SQL 驗收退款後再清除；商品上架狀態與天數一律恢復原狀。不寄信。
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
  const url = env('SUPABASE_URL'), ANON = env('SUPABASE_ANON_KEY');
  const admin = createClient(url, env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const anon = createClient(url, ANON, { auth: { persistSession: false } });
  const email = `ent2-${Date.now()}@example.com`;
  const log: Record<string, unknown>[] = [];
  const before = (await admin.from('products').select('code,active,days').in('code', ['toeic_90', 'toeic_180'])).data || [];
  const access = async () => {
    const r = (await admin.from('paid_users').select('permanent,ends_at').eq('email', email).maybeSingle()).data;
    return r ? { permanent: r.permanent, days_left: days(r.ends_at) } : null;
  };
  const notify = async (label: string, no: string, amt: number) => {
    const p: Record<string, string> = { MerchantID: env('ECPAY_MERCHANT_ID'), MerchantTradeNo: no, PaymentDate: '2026/12/21 00:00:00',
      PaymentType: 'ATM_TAISHIN', PaymentTypeChargeFee: '0', RtnCode: '1', RtnMsg: '交易成功', SimulatePaid: '0',
      StoreID: '', TradeAmt: String(amt), TradeDate: '2026/12/21 00:00:00', TradeNo: 'P' + Date.now(), CustomField1: '', CustomField2: '', CustomField3: '', CustomField4: '' };
    p.CheckMacValue = await mac(p);
    const r = await fetch(`${url}/functions/v1/ecpay-notify`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(p).toString() });
    const o = (await admin.from('orders').select('status,kind,review').eq('trade_no', no).single()).data;
    log.push({ label, http: r.status, body: await r.text(), order: o, access: await access() });
  };
  try {
    await admin.from('products').update({ active: true }).in('code', ['toeic_90', 'toeic_180']);
    const cu = await admin.auth.admin.createUser({ email, email_confirm: true });
    if (cu.error) throw new Error('createUser ' + cu.error.message);
    const gl = await admin.auth.admin.generateLink({ type: 'magiclink', email });
    const v = await anon.auth.verifyOtp({ type: 'magiclink', token_hash: gl.data!.properties.hashed_token });
    if (v.error || !v.data.session) throw new Error('verifyOtp');
    const token = v.data.session.access_token;
    const H = { Authorization: `Bearer ${token}`, apikey: ANON };
    const create = async (label: string, body: Record<string, unknown>) => {
      const r = await fetch(`${url}/functions/v1/ecpay-create`, { method: 'POST',
        headers: { ...H, 'Content-Type': 'application/json', Origin: 'https://sr-lis-test.pages.dev' }, body: JSON.stringify(body) });
      const b = await r.json(); const f = b.fields || {};
      const snap = b.tradeNo ? (await admin.from('orders').select('grant_kind,grant_days,grant_families,item_title').eq('trade_no', b.tradeNo).single()).data : null;
      log.push({ label, http: r.status, error: b.error ?? null, already: b.already ?? null, kind: b.kind ?? null, amount: b.amount ?? null,
        ItemName: f.ItemName ?? null, TotalAmount: f.TotalAmount ?? null, mac_ok: f.CheckMacValue ? (await mac(f)) === f.CheckMacValue : null, snapshot: snap });
      return b;
    };
    const m0 = await fetch(`${url}/functions/v1/paid-content?f=listening-paid.json`, { headers: H });
    log.push({ label: '0_material_before_pay', http: m0.status }); await m0.body?.cancel();
    const a = await create('1_buy_90', { product: 'toeic_90', amount: 1 });
    await notify('2_pay_90', a.tradeNo, a.amount);
    const m1 = await fetch(`${url}/functions/v1/paid-content?f=listening-paid.json`, { headers: H });
    log.push({ label: '3a_material_data', http: m1.status, bytes: (await m1.arrayBuffer()).byteLength });
    const tk = await fetch(`${url}/functions/v1/paid-content?f=lesson4.mp4&mode=ticket`, { headers: H });
    const tkb = await tk.json();
    const st = tkb.url ? await fetch(tkb.url, { headers: { Range: 'bytes=0-1023' } }) : null;
    log.push({ label: '3b_video_ticket_and_range', ticket: tk.status, stream: st?.status ?? null, range: st?.headers.get('content-range') ?? null });
    await st?.body?.cancel();
    const u = await create('4_upgrade_to_180', { product: 'toeic_180', upgrade: true });
    await admin.from('products').update({ days: 200 }).eq('code', 'toeic_180');      // ATM 延遲期間商品被改
    await notify('5_pay_upgrade_after_product_change', u.tradeNo, u.amount);
    await admin.from('products').update({ days: 180 }).eq('code', 'toeic_180');
    await create('6_upgrade_again', { product: 'toeic_180', upgrade: true });
    const r = await create('7_renew_90', { product: 'toeic_90' });
    await notify('8_pay_renew', r.tradeNo, r.amount);
    await create('9_permanent_while_period_on_sale', {});
    await create('10_inactive_product', { product: 'gsat_pass_117' });
    const rm = await fetch(`${url}/functions/v1/entitlement-remind`, { method: 'POST', headers: { 'x-cron-secret': 'wrong' } });
    log.push({ label: '11_remind_without_secret', http: rm.status }); await rm.body?.cancel();
    log.push({ label: 'KEEP', email, orders: [a.tradeNo, u.tradeNo, r.tradeNo] });
  } catch (e) {
    log.push({ error: String((e as Error)?.message ?? e) });
  } finally {
    for (const p of before) await admin.from('products').update({ active: p.active, days: p.days }).eq('code', p.code);
    const after = (await admin.from('products').select('code,active,days').in('code', ['toeic_90', 'toeic_180'])).data;
    log.push({ label: 'PRODUCTS_RESTORED', ok: JSON.stringify(after) === JSON.stringify(before), after });
  }
  return j({ log });
});
