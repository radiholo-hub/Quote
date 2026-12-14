// 綠界全方位金流（AIO）共用邏輯：檢查碼、建單參數、付款通知處理。
// 純 JavaScript（Web Crypto），Deno（Edge Function）與 Node 22（測試）都能直接載入。
// 不含任何金鑰：HashKey／HashIV 由呼叫端從環境變數傳入。

export const AIO_URL = {
  stage: 'https://payment-stage.ecpay.com.tw/Cashier/AioCheckOut/V5',
  prod: 'https://payment.ecpay.com.tw/Cashier/AioCheckOut/V5',
};

// 一次買斷方案。金額只在後端決定，前端傳來的任何金額都不採用。
export const PLAN = { id: 'full', item: '英文助攻隊 多益詞性課程 完整方案' };
const PRICE = { launch: 399, regular: 499, promoEnd: '2026-11-30' }; // 與網站 PRICE 相同

/** 依台灣日期決定售價（開賣優惠至 promoEnd 當天 23:59:59，之後原價）。 */
export function priceFor(now = new Date()) {
  const tw = taipeiParts(now);
  const ymd = `${tw.y}-${tw.M}-${tw.d}`;
  return ymd <= PRICE.promoEnd ? PRICE.launch : PRICE.regular;
}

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

/** 建單參數（含 CheckMacValue）。金額、品名、通知網址都由後端決定。 */
export async function buildOrderFields({ merchantId, hashKey, hashIV, tradeNo, amount, now, returnURL, clientBackURL }) {
  const f = {
    MerchantID: merchantId,
    MerchantTradeNo: tradeNo,
    MerchantTradeDate: tradeDate(now),
    PaymentType: 'aio',
    TotalAmount: String(amount),
    TradeDesc: 'Score Rescue',
    ItemName: PLAN.item,
    ReturnURL: returnURL,
    ChoosePayment: 'ALL',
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
 * db.grant(email, tradeNo)                  加入付費名單（已存在則略過）
 * db.markGranted(tradeNo)                   記錄這筆訂單已開通（之後重複通知不再開通）
 * 任何資料庫操作失敗都必須丟出錯誤：此時回 500「0|…」，綠界會重送，下次通知可補完未完成的步驟。
 * 回傳 {status: HTTP 狀態, body: 給綠界的回應, outcome: 內部結果代碼}
 * 綠界收到 "1|OK" 才停止重送。
 */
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
      await db.grant(order.email, order.trade_no);
      await db.markGranted(order.trade_no);
      return { status: 200, body: '1|OK', outcome: 'grant_recovered' };
    }
    if (order.status !== 'pending' && order.status !== 'failed') {
      return { status: 200, body: '1|OK', outcome: 'ignored_' + order.status };
    }
    const moved = await db.setStatus(order.trade_no, order.status, { ...base, status: 'paid', paid_at: new Date().toISOString() });
    if (!moved) return { status: 500, body: '0|state changed, retry', outcome: 'race' };
    await db.grant(order.email, order.trade_no);
    await db.markGranted(order.trade_no);
    return { status: 200, body: '1|OK', outcome: 'paid' };
  } catch (e) {
    return { status: 500, body: '0|server error', outcome: 'db_error', error: String(e && e.message || e) };
  }
}
