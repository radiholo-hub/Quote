// 綠界全方位金流（AIO）共用邏輯：檢查碼、建單參數、付款通知處理。
// 純 JavaScript（Web Crypto），Deno（Edge Function）與 Node 22（測試）都能直接載入。
// 不含任何金鑰：HashKey／HashIV 由呼叫端從環境變數傳入。

export const AIO_URL = {
  stage: 'https://payment-stage.ecpay.com.tw/Cashier/AioCheckOut/V5',
  prod: 'https://payment.ecpay.com.tw/Cashier/AioCheckOut/V5',
};

// 商品、價格、期限都在資料庫 products 表設定（調價不用改程式）；金額由資料庫函式 order_quote 決定，
// 前端傳來的任何金額都不採用。前端沒指定商品時用現行的永久方案（相容舊網頁）。
export const DEFAULT_PRODUCT = 'toeic_full';
const PRODUCT_RE = /^[a-z0-9_]{2,40}$/;

function pad(n) { return String(n).padStart(2, '0'); }
export function taipeiParts(now = new Date()) {
  const t = new Date(now.getTime() + 8 * 3600 * 1000); // 台灣 UTC+8，無日光節約
  return { y: t.getUTCFullYear(), M: pad(t.getUTCMonth() + 1), d: pad(t.getUTCDate()),
           h: pad(t.getUTCHours()), m: pad(t.getUTCMinutes()), s: pad(t.getUTCSeconds()) };
}
/** 綠界要求的 MerchantTradeDate：yyyy/MM/dd HH:mm:ss（台灣時間） */
export function tradeDate(now = new Date()) {
  const p = taipeiParts(now);
  return `${p.y}/${p.M}/${p.d} ${p.h}:${p.m}:${p.s}`;
}
/** 訂單編號：SR + yyMMddHHmmss + 4 碼亂數，共 18 碼英數（綠界上限 20 碼、不可重複）。 */
export function newTradeNo(now = new Date()) {
  const p = taipeiParts(now);
  const r = new Uint8Array(2); crypto.getRandomValues(r);
  const rand = ((r[0] << 8) | r[1]).toString(36).toUpperCase().padStart(4, '0').slice(-4);
  return `SR${String(p.y).slice(2)}${p.M}${p.d}${p.h}${p.m}${p.s}${rand}`;
}

// 綠界（.NET UrlEncode）規則：- _ . ! * ( ) 不編碼，空白為 +，~ 與 ' 要編碼，最後轉小寫。
function ecpayEncode(s) {
  return encodeURIComponent(s).replace(/%20/g, '+').replace(/~/g, '%7e').replace(/'/g, '%27');
}

/** 計算 CheckMacValue（SHA256，大寫）。params 不需含 CheckMacValue，有也會被排除。 */
export async function checkMac(params, hashKey, hashIV) {
  const keys = Object.keys(params).filter((k) => k !== 'CheckMacValue')
    .sort((a, b) => a.toLowerCase() < b.toLowerCase() ? -1 : a.toLowerCase() > b.toLowerCase() ? 1 : 0);
  const raw = `HashKey=${hashKey}&` + keys.map((k) => `${k}=${params[k]}`).join('&') + `&HashIV=${hashIV}`;
  const enc = ecpayEncode(raw).toLowerCase();
  const buf = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(enc));
  return [...new Uint8Array(buf)].map((b) => b.toString(16).padStart(2, '0')).join('').toUpperCase();
}

function safeEqual(a, b) {
  a = String(a || ''); b = String(b || '');
  if (a.length !== b.length) return false;
  let x = 0; for (let i = 0; i < a.length; i++) x |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return x === 0;
}
export async function verifyMac(params, hashKey, hashIV) {
  const mine = await checkMac(params, hashKey, hashIV);
  return safeEqual(mine, String(params.CheckMacValue || '').toUpperCase());
}

// 只開放信用卡與 ATM 虛擬帳號（老師 12/14 決定：先開信用卡、ATM，保留人工轉帳）。
// ChoosePayment=ALL 時，綠界會顯示商店開通的所有付款方式，所以其餘方式全部列入 IgnorePayment 隱藏
//（綠界文件列出的可隱藏值：Credit、ApplePay、WebATM、ATM、CVS、BARCODE、TWQR、BNPL、WeiXin、DigitalPayment）。
// 12/27 真人驗收發現只隱藏 CVS、BARCODE 時付款頁出現 8 種方式，因此改為全部列出。
export const ECPAY_METHODS = ['Credit', 'ApplePay', 'WebATM', 'ATM', 'CVS', 'BARCODE', 'TWQR', 'BNPL', 'WeiXin', 'DigitalPayment'];
export const ALLOWED_PAYMENT = ['Credit', 'ATM'];
export const IGNORE_PAYMENT = ECPAY_METHODS.filter((m) => !ALLOWED_PAYMENT.includes(m)).join('#');
// 綠界「取號成功、等待繳費」的代碼（ATM 2、超商 10100073、條碼 10100073）：不是付款失敗，訂單維持待付款
const AWAITING_CODES = new Set(['2', '10100073']);

/**
 * 建立訂單（Edge Function ecpay-create 的核心邏輯，資料存取由 deps 注入，方便測試）。
 * body.product：商品代碼（預設 toeic_full）；body.upgrade：true＝有效期內補差額升級。
 * deps.getUser(jwt) → {id,email}|null
 * deps.quote(email, product, upgrade) → {ok, reason, kind, amount, family, base_order, item}（資料庫 order_quote；失敗必須丟出錯誤）
 * deps.insertOrder(row)（失敗丟出錯誤）。
 * 報價查詢失敗時停止建單（不確定目前資格，就不讓使用者付款，避免重複購買）。
 */
export async function handleCreate({ jwt, body, now = new Date() }, cfg, deps) {
  if (cfg.mode !== 'stage' && cfg.mode !== 'prod') return { status: 503, body: { error: 'not_configured' } };
  if (cfg.mode === 'prod' && cfg.merchantId === STAGE_MERCHANT_ID) return { status: 503, body: { error: 'not_configured' } };
  let user = null;
  try { user = jwt ? await deps.getUser(jwt) : null; } catch { user = null; }
  const email = user && user.email ? String(user.email).toLowerCase().trim() : '';
  if (!user || !user.id || !email) return { status: 401, body: { error: 'login_required' } };

  const product = body && typeof body.product === 'string' && body.product ? body.product : DEFAULT_PRODUCT;
  if (!PRODUCT_RE.test(product)) return { status: 400, body: { error: 'bad_product' }, outcome: 'bad_product' };
  const upgrade = !!(body && body.upgrade === true);
  let q;
  try { q = await deps.quote(email, product, upgrade); }
  catch (e) { return { status: 503, body: { error: 'paid_check_failed' }, outcome: 'paid_check_failed', error: String(e && e.message || e) }; }
  if (!q || !q.ok) {
    const reason = (q && q.reason) || 'no_product';
    if (reason === 'already') return { status: 200, body: { already: true }, outcome: 'already' };
    return { status: 409, body: { error: reason }, outcome: reason };
  }
  const amount = Number(q.amount);
  if (!Number.isInteger(amount) || amount <= 0) return { status: 500, body: { error: 'bad_quote' }, outcome: 'bad_quote' };
  // 報價必須帶開通內容；期間制必須有天數（缺少就不建單，避免付款後不知道要開通多久）
  if (!['period', 'permanent', 'pass'].includes(q.grant_kind) || (q.grant_kind === 'period' && !(Number(q.grant_days) > 0)))
    return { status: 500, body: { error: 'bad_quote' }, outcome: 'bad_quote' };

  // 付款完成後「返回商店」的網址：只接受允許的網站來源
  let clientBackURL;
  const back = body && typeof body.back === 'string' ? body.back : '';
  try { if (back && back.length <= 300 && cfg.allowed.includes(new URL(back).origin)) clientBackURL = back; } catch { /* 不帶 */ }

  const tradeNo = newTradeNo(now);
  try {
    // 建單時固定商品、金額與開通內容（天數、到期日、系列）：ATM 延遲付款期間商品改了，也照購買當時開通
    await deps.insertOrder({ trade_no: tradeNo, user_id: user.id, email, plan: product, amount,
      product_code: product, family: q.family, kind: q.kind, base_order: q.base_order || null,
      grant_kind: q.grant_kind || null, grant_days: q.grant_days ?? null, grant_until: q.grant_until || null,
      grant_families: q.grant_families || null, item_title: q.item || null });
  } catch (e) { return { status: 500, body: { error: 'order_failed' }, outcome: 'order_failed', error: String(e && e.message || e) }; }
  const fields = await buildOrderFields({ merchantId: cfg.merchantId, hashKey: cfg.hashKey, hashIV: cfg.hashIV,
    tradeNo, amount, now, returnURL: cfg.returnURL, clientBackURL, itemName: q.item });
  return { status: 200, body: { action: cfg.mode === 'prod' ? AIO_URL.prod : AIO_URL.stage, fields, tradeNo, amount, kind: q.kind },
           outcome: 'created_' + q.kind };
}
export const STAGE_MERCHANT_ID = '3002607';   // 綠界公開測試商店，正式環境禁止使用

/** 建單參數（含 CheckMacValue）。金額、品名、通知網址都由後端決定。 */
export async function buildOrderFields({ merchantId, hashKey, hashIV, tradeNo, amount, now, returnURL, clientBackURL, itemName }) {
  const f = {
    MerchantID: merchantId,
    MerchantTradeNo: tradeNo,
    MerchantTradeDate: tradeDate(now),
    PaymentType: 'aio',
    TotalAmount: String(amount),
    TradeDesc: 'Score Rescue',
    ItemName: String(itemName || '英文助攻隊 多益完整方案').replace(/#/g, ' ').slice(0, 200),   // # 是綠界多品項分隔符號
    ReturnURL: returnURL,
    ChoosePayment: 'ALL',
    IgnorePayment: IGNORE_PAYMENT,   // 只開放信用卡與 ATM 虛擬帳號；其餘付款方式全部隱藏
    EncryptType: '1',
  };
  if (clientBackURL) f.ClientBackURL = clientBackURL;
  f.CheckMacValue = await checkMac(f, hashKey, hashIV);
  return f;
}

/**
 * 處理綠界付款結果通知（ReturnURL）。資料存取透過 db 介面注入，方便測試。
 * db.getOrder(tradeNo) → {trade_no,email,amount,status,granted_at} | null
 * db.recordNotify(tradeNo, params)          紀錄通知次數與內容
 * db.setStatus(tradeNo, fromStatus, patch)  只在目前狀態為 fromStatus 時更新，回傳是否更新
 * db.grantPaid(tradeNo) → 'granted'|'granted_flagged'|'already_member'|'upgrade_invalid'|'already_granted'|'not_paid'|'no_order'
 *     granted_flagged：30 分鐘內同商品重複付款，照常累加但標記待確認；already_member：已是永久會員，不開通、標記待退款；
 *     upgrade_invalid：升級的原訂單已退款或到期，不開通、標記待退款。
 *     資料庫函式 orders_grant_paid：在訂單資料列鎖定下一次完成「確認仍是 paid、寫入會員資格（期間制自動接續）、
 *     記錄開通」，同一個 Email 的開通與退款依序執行，付款通知與退款同時發生也不會出錯。
 * 任何資料庫操作失敗都必須丟出錯誤：此時回 500「0|…」，綠界會重送，下次通知可補完未完成的步驟。
 * 回傳 {status: HTTP 狀態, body: 給綠界的回應, outcome: 內部結果代碼}
 * 綠界收到 "1|OK" 才停止重送。
 */
// 資料庫已處理完這筆付款（開通、或已標記待退款）的結果
const GRANT_DONE = new Set(['granted', 'granted_flagged', 'already_member', 'upgrade_invalid']);

export async function handleNotify(params, cfg, db) {
  if (!(await verifyMac(params, cfg.hashKey, cfg.hashIV))) return { status: 400, body: '0|CheckMacValue error', outcome: 'bad_mac' };
  if (params.MerchantID !== cfg.merchantId) return { status: 400, body: '0|MerchantID error', outcome: 'bad_merchant' };
  try {
    const order = await db.getOrder(params.MerchantTradeNo);
    if (!order) return { status: 404, body: '0|order not found', outcome: 'no_order' };
    await db.recordNotify(order.trade_no, params);

    const base = { ecpay_trade_no: params.TradeNo || null, rtn_code: Number(params.RtnCode), rtn_msg: params.RtnMsg || null,
                   payment_type: params.PaymentType || null, simulate_paid: params.SimulatePaid === '1' };

    // 綠界文件：SimulatePaid=1 是廠商後台「模擬付款」，不是實際付款，不可變更訂單狀態。只記錄、不開通。
    if (params.SimulatePaid === '1') return { status: 200, body: '1|OK', outcome: 'simulate_recorded' };

    // 取號成功、等待繳費（ATM／超商）：不是失敗，維持待付款
    if (AWAITING_CODES.has(String(params.RtnCode))) return { status: 200, body: '1|OK', outcome: 'awaiting_payment' };
    if (params.RtnCode !== '1') {
      if (order.status === 'pending') await db.setStatus(order.trade_no, 'pending', { ...base, status: 'failed' });
      return { status: 200, body: '1|OK', outcome: 'failed' };
    }
    if (Number(params.TradeAmt) !== Number(order.amount)) {
      if (order.status === 'pending' || order.status === 'failed')
        await db.setStatus(order.trade_no, order.status, { ...base, status: 'amount_mismatch' });
      return { status: 200, body: '1|OK', outcome: 'amount_mismatch' };
    }
    if (order.status === 'paid') {
      // 重複通知：已開通過就不再碰付費名單（老師撤銷的資格不會被恢復）；只有上次開通失敗才補開通。
      if (order.granted_at) return { status: 200, body: '1|OK', outcome: 'duplicate' };
      const g = await db.grantPaid(order.trade_no);
      return { status: 200, body: '1|OK', outcome: GRANT_DONE.has(g) ? 'grant_recovered' : 'grant_skipped_' + g };
    }
    if (order.status !== 'pending' && order.status !== 'failed') {
      return { status: 200, body: '1|OK', outcome: 'ignored_' + order.status };
    }
    const moved = await db.setStatus(order.trade_no, order.status, { ...base, status: 'paid', paid_at: new Date().toISOString() });
    if (!moved) return { status: 500, body: '0|state changed, retry', outcome: 'race' };
    // 開通（資料庫內一次完成）。已是永久會員又付款 → 照常記為已付款、不開通，標記待退款，交由老師在綠界後台退款。
    const g = await db.grantPaid(order.trade_no);
    if (g === 'already_member') return { status: 200, body: '1|OK', outcome: 'paid_duplicate' };
    if (g === 'granted') return { status: 200, body: '1|OK', outcome: 'paid' };
    if (g === 'granted_flagged') return { status: 200, body: '1|OK', outcome: 'paid_flagged' };
    if (g === 'upgrade_invalid') return { status: 200, body: '1|OK', outcome: 'paid_upgrade_invalid' };
    return { status: 200, body: '1|OK', outcome: 'paid_grant_skipped_' + g };   // 例如同時被退款：not_paid，不開通
  } catch (e) {
    return { status: 500, body: '0|server error', outcome: 'db_error', error: String(e && e.message || e) };
  }
}
