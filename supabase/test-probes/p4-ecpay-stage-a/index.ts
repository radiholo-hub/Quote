// 測試專案限定（12/27 第四階段 綠界階段 A，伺服器端）：經由真正部署的 ecpay-create／ecpay-notify HTTP 端點，
// 以綠界「公開測試商店」的檢查碼規則送出付款通知，驗證 NT$499／90 天的付款、ATM、失敗、重複、順序顛倒、續購、永久會員、
// 金額不符、模擬付款、偽造檢查碼。退款由 postgres 在 SQL 端執行 orders_mark_refunded（服務金鑰沒有權限），之後再跑 phase=after。
// 臨時帳號前綴 p4ecpay-20261227-；phase=clean 清除全部臨時資料。不寄信、不產生真實交易。執行後改為 410 停用版。
import { createClient } from 'npm:@supabase/supabase-js@2';
const env = (k: string) => Deno.env.get(k) ?? '';
const TOKEN_SHA = 'c08286b782c95b31969352a4aa70e3ccd1527c4046e5d2fac447c2144cf48424';
const PRE = 'p4ecpay-20261227-';
const j = (b: unknown, s = 200) => new Response(JSON.stringify(b, null, 1), { status: s, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
const hex = (b: ArrayBuffer) => [...new Uint8Array(b)].map((x) => x.toString(16).padStart(2, '0')).join('');
const enc = (s: string) => encodeURIComponent(s).replace(/%20/g, '+').replace(/~/g, '%7e').replace(/'/g, '%27');
async function mac(p: Record<string, string>) {
  const keys = Object.keys(p).filter((k) => k !== 'CheckMacValue').sort((a, b) => a.toLowerCase() < b.toLowerCase() ? -1 : 1);
  const raw = `HashKey=${env('ECPAY_HASH_KEY')}&` + keys.map((k) => `${k}=${p[k]}`).join('&') + `&HashIV=${env('ECPAY_HASH_IV')}`;
  return hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(enc(raw).toLowerCase()))).toUpperCase();
}
const days = (a: string | null, b: string | null) => (a && b) ? Math.round((Date.parse(a) - Date.parse(b)) / 864e5 * 100) / 100 : null;

Deno.serve(async (req) => {
  const q = new URL(req.url).searchParams;
  if (hex(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(q.get('t') || ''))) !== TOKEN_SHA) return j({ error: 'no' }, 404);
  const url = env('SUPABASE_URL');
  if (!url.includes('qxjrhqylsfuvdayazcfy') || env('ECPAY_ENV') !== 'stage') return j({ error: 'test project + stage only' }, 409);
  const admin = createClient(url, env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const anon = createClient(url, env('SUPABASE_ANON_KEY'), { auth: { persistSession: false } });
  const phase = q.get('phase') || 'run';
  const log: Record<string, unknown>[] = [];
  const ents = async (email: string) => (await admin.from('entitlements').select('kind,ends_at,order_no,revoked_at,revoke_reason').eq('email', email).eq('family', 'toeic').order('id')).data || [];
  const active = async (email: string) => (await ents(email)).filter((e) => !e.revoked_at && (!e.ends_at || Date.parse(e.ends_at) > Date.now()));
  const order = async (no: string) => (await admin.from('orders').select('status,notify_count,review,granted_at,rtn_code,payment_type,amount,kind,grant_until').eq('trade_no', no).maybeSingle()).data;
  const notify = async (label: string, no: string, over: Record<string, string>) => {
    const p: Record<string, string> = { MerchantID: env('ECPAY_MERCHANT_ID'), MerchantTradeNo: no, PaymentDate: '2026/12/27 10:00:00',
      PaymentType: 'Credit_CreditCard', PaymentTypeChargeFee: '0', RtnCode: '1', RtnMsg: '交易成功', SimulatePaid: '0',
      StoreID: '', TradeAmt: '499', TradeDate: '2026/12/27 10:00:00', TradeNo: 'P4' + Date.now() + Math.floor(Math.random() * 1000), CustomField1: '', CustomField2: '', CustomField3: '', CustomField4: '', ...over };
    p.CheckMacValue = over.CheckMacValue ?? await mac(p);
    const r = await fetch(`${url}/functions/v1/ecpay-notify`, { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body: new URLSearchParams(p).toString() });
    const row = { label, http: r.status, body: (await r.text()).slice(0, 40), order: await order(no) };
    log.push(row); return row;
  };
  const user = async (tag: string) => {
    const email = `${PRE}${tag}@example.com`;
    const cu = await admin.auth.admin.createUser({ email, email_confirm: true });
    if (cu.error) throw new Error('createUser ' + cu.error.message);
    const gl = await admin.auth.admin.generateLink({ type: 'magiclink', email });
    const v = await anon.auth.verifyOtp({ type: 'magiclink', token_hash: gl.data!.properties.hashed_token });
    if (v.error || !v.data.session) throw new Error('verifyOtp ' + tag);
    return { email, id: cu.data.user.id, token: v.data.session.access_token };
  };
  const create = async (label: string, u: { token: string }, body: Record<string, unknown> = { product: 'toeic_90' }) => {
    const r = await fetch(`${url}/functions/v1/ecpay-create`, { method: 'POST',
      headers: { Authorization: `Bearer ${u.token}`, apikey: env('SUPABASE_ANON_KEY'), 'Content-Type': 'application/json', Origin: 'https://sr-lis-test.pages.dev' },
      body: JSON.stringify({ back: 'https://sr-lis-test.pages.dev/score-rescue/?pay=back', ...body }) });
    const b = await r.json().catch(() => ({}));
    const f = b.fields || {};
    log.push({ label, http: r.status, error: b.error ?? null, already: b.already ?? null, amount: b.amount ?? null, tradeNo: b.tradeNo ?? null, ItemName: f.ItemName ?? null,
      TotalAmount: f.TotalAmount ?? null, ChoosePayment: f.ChoosePayment ?? null, action: b.action ?? null, mac_ok: f.CheckMacValue ? (await mac(f)) === f.CheckMacValue : null });
    return b;
  };
  try {
    if (phase === 'clean') {
      const { data: us } = await admin.auth.admin.listUsers({ perPage: 200 });
      const mine = (us?.users || []).filter((u) => (u.email || '').startsWith(PRE));
      const emails = mine.map((u) => u.email!);
      const o = emails.length ? await admin.from('orders').delete().in('email', emails).select('trade_no') : { data: [] };
      const e = emails.length ? await admin.from('entitlements').delete().in('email', emails).select('id') : { data: [] };
      for (const u of mine) await admin.auth.admin.deleteUser(u.id);
      return j({ cleaned: { users: mine.length, orders: (o.data || []).length, entitlements: (e.data || []).length } });
    }
    if (phase === 'after') {
      // 退款（SQL 端 orders_mark_refunded）之後：綠界重送付款通知不得恢復；退款帳號沒有有效權益
      const s = JSON.parse(q.get('s') || '{}');
      for (const [tag, no] of Object.entries(s.refunded || {})) {
        const email = `${PRE}${tag}@example.com`;
        log.push({ label: `A9_${tag}_after_refund`, order: await order(no as string), active: (await active(email)).length, ents: await ents(email) });
        await notify(`A12_${tag}_resend_after_refund`, no as string, { TradeAmt: '499' });
        log.push({ label: `A12_${tag}_check`, active: (await active(email)).length });
      }
      return j({ log });
    }
    const t0 = new Date().toISOString();
    // A1 信用卡付款成功
    const u1 = await user('credit');
    const o1 = await create('A1_create', u1);
    await notify('A1_credit_paid', o1.tradeNo, {});
    log.push({ label: 'A1_ent', ents: await ents(u1.email), days_from_now: days((await active(u1.email))[0]?.ends_at ?? null, t0) });
    // A5 重送 3 次
    for (let i = 1; i <= 3; i++) await notify('A5_resend_' + i, o1.tradeNo, {});
    log.push({ label: 'A5_check', ents_count: (await ents(u1.email)).length });
    // 已付費再建單：toeic_90 → 續購報價（renew）
    await create('A1_create_again_renew_quote', u1);
    // A2 ATM：取號不開通 → 付款通知開通 → 晚到的取號通知（順序顛倒）不影響
    const u2 = await user('atm');
    const o2 = await create('A2_create', u2);
    await notify('A2_atm_issued', o2.tradeNo, { RtnCode: '2', RtnMsg: 'Get VirtualAccount Succeeded', PaymentType: 'ATM_TAISHIN' });
    log.push({ label: 'A2_after_issue', active: (await active(u2.email)).length });
    await notify('A2_atm_paid', o2.tradeNo, { PaymentType: 'ATM_TAISHIN' });
    await notify('A5_atm_issue_arrives_late', o2.tradeNo, { RtnCode: '2', RtnMsg: 'Get VirtualAccount Succeeded', PaymentType: 'ATM_TAISHIN' });
    log.push({ label: 'A2_ent', active: (await active(u2.email)).length, days_from_now: days((await active(u2.email))[0]?.ends_at ?? null, t0) });
    // A4 付款失敗：不開通、可重新購買
    const u3 = await user('fail');
    const o3 = await create('A4_create', u3);
    await notify('A4_failed', o3.tradeNo, { RtnCode: '10100058', RtnMsg: '付款失敗' });
    log.push({ label: 'A4_check', active: (await active(u3.email)).length });
    const o3b = await create('A4_create_again_after_fail', u3);
    // 金額不符、模擬付款、偽造檢查碼、錯誤商店代號
    await notify('X_amount_mismatch', o3b.tradeNo, { TradeAmt: '1' });
    await notify('X_simulate_paid', o3b.tradeNo, { SimulatePaid: '1' });
    await notify('X_forged_mac', o3b.tradeNo, { CheckMacValue: 'X'.repeat(64) });
    await notify('X_wrong_merchant', o3b.tradeNo, { MerchantID: '1234567' });
    log.push({ label: 'X_check', active: (await active(u3.email)).length });
    // A6 剩 60 天續購；A7 剩 5 天續購
    for (const [tag, left] of [['renew60', 60], ['renew5', 5]] as const) {
      const u = await user(tag);
      const a = await create(`R_${tag}_first`, u);
      await notify(`R_${tag}_first_paid`, a.tradeNo, {});
      const end = new Date(Date.now() + left * 864e5).toISOString();
      await admin.from('entitlements').update({ ends_at: end }).eq('order_no', a.tradeNo);
      const b = await create(`R_${tag}_renew_create`, u);
      await notify(`R_${tag}_renew_paid`, b.tradeNo, {});
      const act = await active(u.email);
      const last = act.map((e) => e.ends_at as string).sort().pop() ?? null;
      log.push({ label: `R_${tag}_check`, active: act.length, latest_end_minus_old_end_days: days(last, end), days_from_now: days(last, new Date().toISOString()) });
    }
    // A8 永久會員：建單被拒（already）
    const u4 = await user('perm');
    await admin.from('entitlements').insert({ email: u4.email, family: 'toeic', product_code: 'toeic_full', kind: 'permanent', starts_at: t0, source: 'p4-probe-permanent' });
    await create('A8_permanent_create', u4);
    // 退款用：另一位一般購買者
    const u5 = await user('refund');
    const o5 = await create('A9_create', u5);
    await notify('A9_paid', o5.tradeNo, {});
    log.push({ label: 'NEXT', refund_these: { credit: o1.tradeNo, refund: o5.tradeNo, atm: o2.tradeNo } });
  } catch (e) {
    log.push({ error: String((e as Error)?.message ?? e) });
  }
  return j({ log });
});
