// node --test supabase/tests/ecpay.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { checkMac, verifyMac, handleNotify, handleCreate, buildOrderFields, newTradeNo, tradeDate, IGNORE_PAYMENT } from '../functions/_shared/ecpay.js';

// 綠界公開的測試環境金鑰（官方文件公開值，只能用於 payment-stage）
const KEY = 'pwFHCqoQZGmho4w6', IV = 'EkRm7iFT261dpevs', MID = '3002607';

test('建單檢查碼：綠界官方範例', async () => {
  const p = { ChoosePayment: 'ALL', EncryptType: '1', ItemName: 'myItem', MerchantID: '3002607',
    MerchantTradeDate: '2025/02/08 09:27:23', MerchantTradeNo: 'ECPay1738978043', PaymentType: 'aio',
    ReturnURL: 'https://08f6-211-23-76-78.ngrok-free.app/returnurl.php', TotalAmount: '30', TradeDesc: 'Trade' };
  assert.equal(await checkMac(p, KEY, IV), 'F1FB466ED0D6713DAC7158AB6705914E37C93BD44FB8FA44C17F80CD17BB5728');
});

const NOTIFY = { CustomField1: '', CustomField2: '', CustomField3: '', CustomField4: '', MerchantID: '3002607',
  MerchantTradeNo: 'ECPay1738978034', PaymentDate: '2025/02/08 09:32:20', PaymentType: 'Credit_CreditCard',
  PaymentTypeChargeFee: '1', RtnCode: '1', RtnMsg: '交易成功', SimulatePaid: '0', StoreID: '', TradeAmt: '30',
  TradeDate: '2025/02/08 09:27:18', TradeNo: '2502080927183709',
  CheckMacValue: 'C66199663DD43BF01058218601BEE874315E5FF57A1FE112A9114AC3701947BA' };

test('付款通知檢查碼：綠界官方範例（含中文 RtnMsg）', async () => {
  assert.equal(await verifyMac(NOTIFY, KEY, IV), true);
  assert.equal(await verifyMac({ ...NOTIFY, TradeAmt: '3000' }, KEY, IV), false, '改金額後檢查碼不符');
});

function fakeDb(order, opts = {}) {
  const s = { order: order && { granted_at: null, ...order }, notifies: 0, grants: [...(opts.members || [])], failGrant: opts.failGrant || 0 };
  return { s, db: {
    async getOrder(no) { return s.order && s.order.trade_no === no ? { ...s.order } : null; },
    async recordNotify() { s.notifies++; },
    async setStatus(no, from, patch) { if (s.order.status !== from) return false; Object.assign(s.order, patch); return true; },
    // 模擬資料庫函式 orders_grant_paid（訂單鎖定下一次完成）
    async grantPaid(no) {
      if (s.failGrant > 0) { s.failGrant--; throw new Error('paid_users write failed'); }
      if (!s.order || s.order.trade_no !== no) return 'no_order';
      if (s.order.status !== 'paid') return 'not_paid';
      if (s.order.granted_at) return 'already_granted';
      const existed = s.grants.includes(s.order.email);
      if (!existed) s.grants.push(s.order.email);
      else if ((s.notes || {})[s.order.email] !== 'ecpay:' + no && !s.order.review) s.order.review = 'duplicate_payment';
      s.order.granted_at = 'now';
      return existed ? 'already_member' : 'granted';
    },
  } };
}
const CFG = { merchantId: MID, hashKey: KEY, hashIV: IV };
async function signed(over) { const p = { ...NOTIFY, ...over }; delete p.CheckMacValue; p.CheckMacValue = await checkMac(p, KEY, IV); return p; }
const ORDER = { trade_no: 'ECPay1738978034', email: 'buyer@example.com', amount: 30, status: 'pending' };

test('付款成功：開通一次', async () => {
  const { s, db } = fakeDb(ORDER);
  const r = await handleNotify(NOTIFY, CFG, db);
  assert.deepEqual([r.body, r.outcome, s.order.status, s.grants], ['1|OK', 'paid', 'paid', ['buyer@example.com']]);
});

test('重複通知：回 1|OK、不重複開通', async () => {
  const { s, db } = fakeDb(ORDER);
  await handleNotify(NOTIFY, CFG, db);
  const r = await handleNotify(NOTIFY, CFG, db);
  assert.equal(r.outcome, 'duplicate'); assert.equal(s.grants.length, 1); assert.equal(s.notifies, 2);
});

test('檢查碼錯誤（偽造通知）：拒絕、不開通、不碰訂單', async () => {
  const { s, db } = fakeDb(ORDER);
  const r = await handleNotify({ ...NOTIFY, CheckMacValue: 'A'.repeat(64) }, CFG, db);
  assert.equal(r.status, 400); assert.equal(s.order.status, 'pending'); assert.equal(s.grants.length, 0); assert.equal(s.notifies, 0);
});

test('金額不符（通知金額 ≠ 後端訂單金額）：不開通', async () => {
  const { s, db } = fakeDb({ ...ORDER, amount: 499 });
  const r = await handleNotify(NOTIFY, CFG, db);
  assert.equal(r.outcome, 'amount_mismatch'); assert.equal(s.order.status, 'amount_mismatch'); assert.equal(s.grants.length, 0);
});

test('付款失敗：標記 failed、不開通', async () => {
  const { s, db } = fakeDb(ORDER);
  const r = await handleNotify(await signed({ RtnCode: '10100058', RtnMsg: '付款失敗' }), CFG, db);
  assert.equal(r.outcome, 'failed'); assert.equal(s.order.status, 'failed'); assert.equal(s.grants.length, 0);
});

test('失敗後同一訂單改付成功：可開通', async () => {
  const { s, db } = fakeDb(ORDER);
  await handleNotify(await signed({ RtnCode: '10100058' }), CFG, db);
  const r = await handleNotify(NOTIFY, CFG, db);
  assert.equal(r.outcome, 'paid'); assert.equal(s.grants.length, 1);
});

test('模擬付款（SimulatePaid=1）：依綠界文件不變更訂單、不開通，只記錄', async () => {
  const f = fakeDb(ORDER);
  const r = await handleNotify(await signed({ SimulatePaid: '1' }), CFG, f.db);
  assert.equal(r.outcome, 'simulate_recorded'); assert.equal(f.s.order.status, 'pending'); assert.equal(f.s.grants.length, 0); assert.equal(f.s.notifies, 1);
});

test('訂單已改 paid 但付費名單寫入失敗：回 500 讓綠界重送，重送時補開通一次', async () => {
  const f = fakeDb(ORDER, { failGrant: 1 });
  let r = await handleNotify(NOTIFY, CFG, f.db);
  assert.equal(r.status, 500); assert.equal(r.body.startsWith('0|'), true); assert.equal(f.s.order.status, 'paid'); assert.equal(f.s.grants.length, 0);
  r = await handleNotify(NOTIFY, CFG, f.db);
  assert.equal(r.outcome, 'grant_recovered'); assert.equal(r.body, '1|OK'); assert.deepEqual(f.s.grants, ['buyer@example.com']);
});

test('已開通後被撤銷：重複通知不會恢復付費資格', async () => {
  const f = fakeDb(ORDER);
  await handleNotify(NOTIFY, CFG, f.db);
  f.s.grants = [];                      // 老師撤銷資格
  const r = await handleNotify(NOTIFY, CFG, f.db);
  assert.equal(r.outcome, 'duplicate'); assert.equal(f.s.grants.length, 0);
});

test('資料庫讀取失敗：回 500，不回 1|OK', async () => {
  const f = fakeDb(ORDER); f.db.getOrder = async () => { throw new Error('db down'); };
  const r = await handleNotify(NOTIFY, CFG, f.db);
  assert.equal(r.status, 500); assert.equal(r.outcome, 'db_error');
});

test('不明訂單、錯誤商店代號：拒絕', async () => {
  let f = fakeDb(ORDER);
  assert.equal((await handleNotify(await signed({ MerchantTradeNo: 'NOPE' }), CFG, f.db)).outcome, 'no_order');
  assert.equal((await handleNotify(await signed({ MerchantID: '9999999' }), CFG, f.db)).outcome, 'bad_merchant');
  assert.equal(f.s.grants.length, 0);
});

test('建單參數：金額由後端決定且檢查碼正確', async () => {
  const now = new Date('2026-12-13T01:00:00Z');
  const f = await buildOrderFields({ merchantId: MID, hashKey: KEY, hashIV: IV, tradeNo: 'SR2612130900ABCD', amount: 499, now,
    returnURL: 'https://example.supabase.co/functions/v1/ecpay-notify', clientBackURL: 'https://example.com/back', itemName: '英文助攻隊 多益#完整方案' });
  assert.equal(f.ItemName, '英文助攻隊 多益 完整方案');   // # 是綠界多品項分隔，不可出現在單一品名
  assert.equal(f.TotalAmount, '499'); assert.equal(f.MerchantTradeDate, '2026/12/13 09:00:00');
  assert.equal(f.ChoosePayment, 'ALL'); assert.equal(f.IgnorePayment, 'ApplePay#WebATM#CVS#BARCODE#TWQR#BNPL#WeiXin#DigitalPayment'); assert.equal(IGNORE_PAYMENT, 'ApplePay#WebATM#CVS#BARCODE#TWQR#BNPL#WeiXin#DigitalPayment');   // 只開信用卡、ATM（其餘全部隱藏）
  for (const m of ['Credit', 'ATM']) assert.ok(!f.IgnorePayment.split('#').includes(m), m + ' 不可被隱藏');
  for (const m of ['ApplePay', 'WebATM', 'CVS', 'BARCODE', 'TWQR', 'BNPL', 'WeiXin', 'DigitalPayment']) assert.ok(f.IgnorePayment.split('#').includes(m), m + ' 必須隱藏');
  assert.ok(f.IgnorePayment.length <= 100, 'IgnorePayment 上限 100 字');
  assert.equal(await verifyMac(f, KEY, IV), true);
});

test('訂單編號：18 碼英數、可重複產生不同值', () => {
  const a = newTradeNo(), b = newTradeNo();
  assert.match(a, /^SR\d{12}[0-9A-Z]{4}$/); assert.equal(a.length, 18); assert.notEqual(a, b);
  assert.equal(tradeDate(new Date('2026-01-02T03:04:05Z')), '2026/01/02 11:04:05');
});


// ---- 12/15：付款方式、重複付款、退款、建單錯誤處理 ----
test('ATM／超商取號成功（等待繳費）：不是失敗，維持待付款、不開通', async () => {
  for (const code of ['2', '10100073']) {
    const { s, db } = fakeDb(ORDER);
    const r = await handleNotify(await signed({ RtnCode: code, RtnMsg: 'Get VirtualAccount Succeeded' }), CFG, db);
    assert.deepEqual([r.body, r.outcome, s.order.status, s.grants.length], ['1|OK', 'awaiting_payment', 'pending', 0]);
    const ok = await handleNotify(NOTIFY, CFG, db);                       // 之後真的繳費
    assert.equal(ok.outcome, 'paid'); assert.equal(s.grants.length, 1);
  }
});

test('重複付款：付款前已是付費會員 → 照常記錄已付款，但標記待退款', async () => {
  const { s, db } = fakeDb(ORDER, { members: ['buyer@example.com'] });
  const r = await handleNotify(NOTIFY, CFG, db);
  assert.equal(r.outcome, 'paid_duplicate'); assert.equal(s.order.status, 'paid'); assert.equal(s.order.review, 'duplicate_payment');
  assert.equal(s.grants.length, 1);
});

test('同一帳號兩筆訂單都付款：第二筆標記待退款', async () => {
  const a = fakeDb(ORDER);
  await handleNotify(NOTIFY, CFG, a.db);
  const b = fakeDb({ ...ORDER }, { members: a.s.grants });
  const r = await handleNotify(NOTIFY, CFG, b.db);
  assert.equal(r.outcome, 'paid_duplicate'); assert.equal(b.s.order.review, 'duplicate_payment');
});

test('已退款訂單：綠界重送付款通知也不會再開通', async () => {
  const { s, db } = fakeDb({ ...ORDER, status: 'refunded', granted_at: 'then' });
  const r = await handleNotify(NOTIFY, CFG, db);
  assert.deepEqual([r.body, r.outcome, s.order.status, s.grants.length], ['1|OK', 'ignored_refunded', 'refunded', 0]);
});

// handleCreate
const CCFG = { mode: 'stage', merchantId: MID, hashKey: KEY, hashIV: IV, allowed: ['https://radiholo-hub.github.io'], returnURL: 'https://x.supabase.co/functions/v1/ecpay-notify' };
// 模擬資料庫 order_quote（實際規則在 SQL，回歸測試見 entitlements.test.sql）
// 12/20：報價多了開通內容快照（grant_*），模擬資料跟著補上
const QUOTE = { ok: true, reason: 'ok', kind: 'new', amount: 499, family: 'toeic', base_order: null, item: '英文助攻隊 多益完整方案',
  grant_kind: 'permanent', grant_days: null, grant_until: null, grant_families: ['toeic'] };
function cdeps(o = {}) {
  const s = { inserted: [], quotes: [] };
  return { s, deps: {
    getUser: async (j) => (j === 'good' ? { id: 'u1', email: 'Buyer@Example.com ' } : null),
    quote: o.quote || (async (email, product, upgrade) => { s.quotes.push([email, product, upgrade]); return QUOTE; }),
    insertOrder: o.insertOrder || (async (row) => { s.inserted.push(row); }),
  } };
}

test('建單：資格／報價查詢失敗 → 停止建單（503），不建立訂單', async () => {
  const { s, deps } = cdeps({ quote: async () => { throw new Error('db down'); } });
  const r = await handleCreate({ jwt: 'good', body: {} }, CCFG, deps);
  assert.equal(r.status, 503); assert.equal(r.body.error, 'paid_check_failed'); assert.equal(s.inserted.length, 0);
  assert.equal(r.body.fields, undefined);
});

test('建單：已是永久會員（報價 already）→ 不建單', async () => {
  const { s, deps } = cdeps({ quote: async () => ({ ok: false, reason: 'already' }) });
  const r = await handleCreate({ jwt: 'good', body: {} }, CCFG, deps);
  assert.deepEqual(r.body, { already: true }); assert.equal(s.inserted.length, 0);
});

test('建單：未上架商品、沒有可升級的方案 → 409，不建單', async () => {
  for (const reason of ['no_product', 'no_upgrade_base']) {
    const { s, deps } = cdeps({ quote: async () => ({ ok: false, reason }) });
    const r = await handleCreate({ jwt: 'good', body: { product: 'toeic_365', upgrade: true } }, CCFG, deps);
    assert.equal(r.status, 409); assert.equal(r.body.error, reason); assert.equal(s.inserted.length, 0);
  }
});

test('建單：商品代碼格式錯誤 → 400，不查資料庫', async () => {
  const { s, deps } = cdeps();
  const r = await handleCreate({ jwt: 'good', body: { product: "x'; drop table orders;--" } }, CCFG, deps);
  assert.equal(r.status, 400); assert.equal(s.quotes.length, 0); assert.equal(s.inserted.length, 0);
});

test('建單：沒指定商品 → 現行永久方案；指定期間制與升級 → 依報價寫入商品、類型、原訂單', async () => {
  const a = cdeps();
  await handleCreate({ jwt: 'good', body: {} }, CCFG, a.deps);
  assert.deepEqual(a.s.quotes[0], ['buyer@example.com', 'toeic_full', false]);
  const up = { ok: true, reason: 'ok', kind: 'upgrade', amount: 200, family: 'toeic', base_order: 'SR1', item: '英文助攻隊 多益 365 天完整版（升級補差額）',
    grant_kind: 'period', grant_days: 275, grant_until: null, grant_families: ['toeic'] };
  const b = cdeps({ quote: async (e, p, u) => { b.s.quotes.push([e, p, u]); return up; } });
  const r = await handleCreate({ jwt: 'good', body: { product: 'toeic_365', upgrade: true, amount: 1 } }, CCFG, b.deps);
  assert.deepEqual(b.s.quotes[0], ['buyer@example.com', 'toeic_365', true]);
  assert.equal(r.body.amount, 200); assert.equal(r.body.fields.TotalAmount, '200'); assert.equal(r.body.kind, 'upgrade');
  assert.match(r.body.fields.ItemName, /升級補差額/);
  const row = b.s.inserted[0];
  assert.deepEqual([row.product_code, row.kind, row.base_order, row.family, row.amount], ['toeic_365', 'upgrade', 'SR1', 'toeic', 200]);
  // upgrade 必須是布林 true，字串 "true" 不算
  const c = cdeps();
  await handleCreate({ jwt: 'good', body: { product: 'toeic_365', upgrade: 'true' } }, CCFG, c.deps);
  assert.equal(c.s.quotes[0][2], false);
});

test('建單：報價金額異常（0 或非整數）→ 500，不建單', async () => {
  for (const amount of [0, -1, 1.5, null]) {
    const { s, deps } = cdeps({ quote: async () => ({ ...QUOTE, amount }) });
    const r = await handleCreate({ jwt: 'good', body: {} }, CCFG, deps);
    assert.equal(r.status, 500); assert.equal(s.inserted.length, 0);
  }
});

test('建單：未登入或憑證無效 → 401', async () => {
  for (const jwt of ['', 'bad']) {
    const { s, deps } = cdeps();
    const r = await handleCreate({ jwt, body: {} }, CCFG, deps);
    assert.equal(r.status, 401); assert.equal(s.inserted.length, 0);
  }
});

test('建單：金額由伺服器決定、Email 小寫、只開信用卡＋ATM、返回網址限允許網站', async () => {
  const now = new Date('2026-12-15T01:00:00Z');
  const { s, deps } = cdeps();
  const r = await handleCreate({ jwt: 'good', body: { amount: 1, back: 'https://radiholo-hub.github.io/Quote/score-rescue/?pay=back#pricing' }, now }, CCFG, deps);
  assert.equal(r.status, 200); assert.equal(r.body.amount, 499); assert.equal(s.inserted[0].amount, 499);   // 前端傳的 amount: 1 不採用
  assert.equal(s.inserted[0].email, 'buyer@example.com'); assert.equal(r.body.fields.IgnorePayment, 'ApplePay#WebATM#CVS#BARCODE#TWQR#BNPL#WeiXin#DigitalPayment');
  assert.match(r.body.fields.ClientBackURL, /^https:[/][/]radiholo-hub.github.io[/]/);
  assert.equal(await verifyMac(r.body.fields, KEY, IV), true);
  const evil = await handleCreate({ jwt: 'good', body: { back: 'https://evil.example/x' }, now }, CCFG, cdeps().deps);
  assert.equal(evil.body.fields.ClientBackURL, undefined);
});

test('建單：訂單寫入失敗 → 500，不回傳付款欄位', async () => {
  const { deps } = cdeps({ insertOrder: async () => { throw new Error('insert failed'); } });
  const r = await handleCreate({ jwt: 'good', body: {} }, CCFG, deps);
  assert.equal(r.status, 500); assert.equal(r.body.fields, undefined);
});

test('建單：正式環境誤用測試商店代號 → 拒絕', async () => {
  const { s, deps } = cdeps();
  const r = await handleCreate({ jwt: 'good', body: {} }, { ...CCFG, mode: 'prod' }, deps);
  assert.equal(r.status, 503); assert.equal(s.inserted.length, 0);
});

// 退款 SQL（orders_mark_refunded）在 Postgres 執行，完整回歸測試是 supabase/tests/orders_refund.test.sql（測試專案執行）。
// 這裡在 CI 確認保護條件沒有被拿掉：其他有效購買來源（人工轉帳、另一筆有效訂單）不得因退款被刪除。
test('退款函式：保留其他有效購買來源的條件仍在，且有對應的 SQL 回歸測試', async () => {
  const { readFile } = await import('node:fs/promises');
  const sql = await readFile(new URL('../migrations/20261215000000_orders_refund_review.sql', import.meta.url), 'utf8');
  for (const s of ["why := 'other_paid_order'", "why := 'other_purchase_source'", "src = 'ecpay:' || x.trade_no",
                   "x.status = 'refunded'", 'security invoker', 'from public, anon, authenticated, service_role'])
    assert.ok(sql.includes(s), s);
  const t = await readFile(new URL('./orders_refund.test.sql', import.meta.url), 'utf8');
  for (const s of ["'人工轉帳 2026-12-01'", 'FAIL A', 'FAIL C2', 'FAIL D2', 'FAIL I', 'FAIL J', 'FAIL K', 'FAIL M1', 'FAIL M2', 'FAIL M3', 'ALL PASS']) assert.ok(t.includes(s), s);
});


// ---- 12/15 晚：付款通知與退款同時發生 ----
test('付款通知寫入 paid 後，開通前訂單已被退款 → 不開通（不會讓已退款訂單又開通）', async () => {
  const { s, db } = fakeDb(ORDER);
  const set = db.setStatus;
  db.setStatus = async (...a) => { const ok = await set(...a); s.order.status = 'refunded'; return ok; };   // 退款剛好插在中間
  const r = await handleNotify(NOTIFY, CFG, db);
  assert.equal(r.body, '1|OK'); assert.equal(r.outcome, 'paid_grant_skipped_not_paid'); assert.equal(s.grants.length, 0);
});

test('補開通途中訂單被退款 → 不補開通', async () => {
  const f = fakeDb({ ...ORDER, status: 'paid', granted_at: null });
  const get = f.db.getOrder;
  f.db.getOrder = async (no) => { const o = await get(no); f.s.order.status = 'refunded'; return o; };
  const r = await handleNotify(NOTIFY, CFG, f.db);
  assert.equal(r.outcome, 'grant_skipped_not_paid'); assert.equal(f.s.grants.length, 0);
});

test('開通由資料庫一次完成：notify 不再分開寫付費名單或開通時間', async () => {
  const { readFile } = await import('node:fs/promises');
  const ts = await readFile(new URL('../functions/ecpay-notify/index.ts', import.meta.url), 'utf8');
  assert.ok(ts.includes("rpc('orders_grant_paid'"));
  assert.ok(!ts.includes("from('paid_users')"), 'notify 不得直接寫 paid_users');
  const sql = await readFile(new URL('../migrations/20261215000000_orders_refund_review.sql', import.meta.url), 'utf8');
  assert.match(sql, /where trade_no = p_trade_no for update/);                 // 開通鎖定訂單
  assert.match(sql, /where x\.email = em order by x\.trade_no for update/);    // 退款鎖定同 Email 所有訂單
  assert.ok(sql.includes("'retained-after-refund:'"));                         // 指定保留會被記錄
  assert.ok(sql.includes("where p.email = o.email and p.note like 'ecpay:%';"),  // 不論來源訂單是否已退款，指定保留都生效
    '指定保留必須套用到任何線上付款來源');
});


// ---- 12/18：多產品與有效期限（資料庫規則在 20261218000000_entitlements.sql，回歸測試 entitlements.test.sql） ----
test('付款通知：重複付款（同商品 30 分鐘內）、升級原單失效 → 回 1|OK 並記錄結果', async () => {
  for (const [g, outcome] of [['granted_flagged', 'paid_flagged'], ['upgrade_invalid', 'paid_upgrade_invalid'], ['already_member', 'paid_duplicate']]) {
    const { db } = fakeDb(ORDER);
    db.grantPaid = async () => g;
    const r = await handleNotify(NOTIFY, CFG, db);
    assert.deepEqual([r.body, r.outcome], ['1|OK', outcome]);
  }
});

test('付款通知：補開通結果為已標記待退款／重複付款，也算已處理', async () => {
  for (const g of ['granted_flagged', 'upgrade_invalid']) {
    const f = fakeDb({ ...ORDER, status: 'paid', granted_at: null });
    f.db.grantPaid = async () => g;
    assert.equal((await handleNotify(NOTIFY, CFG, f.db)).outcome, 'grant_recovered');
  }
});

test('有效期限架構：關鍵保護條件仍在，且有對應的 SQL 回歸測試', async () => {
  const { readFile } = await import('node:fs/promises');
  const sql = await readFile(new URL('../migrations/20261218000000_entitlements.sql', import.meta.url), 'utf8');
  for (const s of [
    'alter table public.paid_users rename to paid_users_legacy',            // 舊名單凍結保留
    "'legacy:' || coalesce(p.note, '')",                                    // 既有永久會員轉入
    'create view public.paid_users with (security_invoker = on)',           // 網站查詢不用改，只看得到自己
    'refund the upgrade order first',                                       // 先退升級單
    "and e.source not like 'retained-after-refund:%'",                      // 指定保留不撤銷
    "pg_advisory_xact_lock(hashtext('ent:' || o.email))",                   // 開通與退款依序執行
    'grant execute on function public.order_quote(text, text, boolean) to service_role',
    'revoke execute on function public.orders_mark_refunded(text, boolean) from public, anon, authenticated, service_role',
    "p_family text default 'toeic'",
    "revoke insert, update, delete, truncate on public.entitlements from anon, authenticated",
    'revoke execute on function public.ent_grant_manual(text, text, text) from public, anon, authenticated, service_role',
    'revoke execute on function public.ent_start_trial(text) from public, anon, authenticated;',   // 學測體驗上線前不開放
  ]) assert.ok(sql.includes(s), s);
  const t = await readFile(new URL('./entitlements.test.sql', import.meta.url), 'utf8');
  for (const c of ['A2', 'B2', 'B3', 'C2', 'C3', 'D1', 'D2', 'E1', 'F1', 'G1', 'G4', 'H1', 'I3', 'J1', 'K1', 'L2', 'M3', 'N2', 'N3', 'O2', 'P1', 'P2', 'ENT_TESTS_PASS'])
    assert.ok(t.includes(c), c);
});


// ---- 12/20 第一輪審查：建單固定開通內容 ----
test('建單：訂單寫入開通內容快照（天數、系列、品名），付款時照建單當時開通', async () => {
  const q = { ok: true, reason: 'ok', kind: 'new', amount: 399, family: 'toeic', base_order: null, item: '英文助攻隊 多益 90 天方案',
              grant_kind: 'period', grant_days: 90, grant_until: null, grant_families: ['toeic'] };
  const { s, deps } = cdeps({ quote: async () => q });
  const r = await handleCreate({ jwt: 'good', body: { product: 'toeic_90' } }, CCFG, deps);
  assert.equal(r.status, 200);
  const row = s.inserted[0];
  assert.deepEqual([row.grant_kind, row.grant_days, row.grant_until, row.grant_families, row.item_title, row.amount],
                   ['period', 90, null, ['toeic'], '英文助攻隊 多益 90 天方案', 399]);
});

test('建單：報價缺少開通內容、或期間制沒有天數 → 不建單', async () => {
  for (const bad of [{ grant_kind: undefined }, { grant_kind: 'period', grant_days: null }, { grant_kind: 'period', grant_days: 0 }, { grant_kind: 'weird' }]) {
    const { s, deps } = cdeps({ quote: async () => ({ ...QUOTE, ...bad }) });
    const r = await handleCreate({ jwt: 'good', body: {} }, CCFG, deps);
    assert.equal(r.status, 500); assert.equal(s.inserted.length, 0);
  }
});
