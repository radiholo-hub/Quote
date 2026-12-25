// 到期提醒（到期前 7 天、前 1 天）：中文 Email。資料庫函式 ent_due_reminders 找出該寄的人，
// 先登記再寄（寄過、或正在寄的不重寄）；寄送失敗會取消登記，下次執行再試。
// 純 JavaScript，Deno（Edge Function）與 Node 22（測試）都能載入；不含任何金鑰。

export const FAMILY_NAME = { toeic: '多益', gsat: '學測英文', gept: '全民英檢', cap: '國中會考' };
export const SITE = { toeic: 'https://radiholo-hub.github.io/Quote/score-rescue/', gsat: 'https://radiholo-hub.github.io/Quote/gsat/' };

/** 台灣日期「YYYY 年 M 月 D 日」 */
export function twDate(iso) {
  const t = new Date(new Date(iso).getTime() + 8 * 3600 * 1000);
  return `${t.getUTCFullYear()} 年 ${t.getUTCMonth() + 1} 月 ${t.getUTCDate()} 日`;
}
const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));

/** 提醒信內容（不自動續訂：只提醒，續購由學員自己決定） */
export function reminderEmail({ family, ends_at, days_left }) {
  const name = FAMILY_NAME[family] || family;
  const url = (SITE[family] || SITE.toeic) + '#pricing';
  const date = twDate(ends_at);
  const when = days_left === 1 ? '明天' : `${days_left} 天後`;
  const subject = `【英文助攻隊】你的${name}方案${when}到期（${date}）`;
  const text = [
    `你好：`,
    ``,
    `你的英文助攻隊${name}方案將在 ${date} 到期（${when}）。`,
    `到期後會自動恢復為免費會員，學習紀錄、錯題本都會保留，不會被刪除。`,
    ``,
    `本方案不會自動續訂、不會自動扣款。如果想繼續使用完整功能，可以到網站續購，天數會接在原本的到期日之後：`,
    url,
    ``,
    `有任何問題，歡迎回覆這封信或加官方 LINE：@419zbhxy`,
    `英文助攻隊 Score Rescue`,
  ].join('\n');
  const html = `<div style="font-family:'Noto Sans TC',sans-serif;line-height:1.8;color:#222;max-width:560px">
<p>你好：</p>
<p>你的英文助攻隊<b>${esc(name)}</b>方案將在 <b>${esc(date)}</b> 到期（${esc(when)}）。<br>到期後會自動恢復為免費會員，學習紀錄、錯題本都會保留，不會被刪除。</p>
<p>本方案<b>不會自動續訂、不會自動扣款</b>。如果想繼續使用完整功能，可以到網站續購，天數會接在原本的到期日之後。</p>
<p><a href="${esc(url)}" style="display:inline-block;background:#6B2D3C;color:#fff;padding:10px 20px;border-radius:6px;text-decoration:none">前往續購</a></p>
<p style="color:#666;font-size:14px">有任何問題，歡迎回覆這封信或加官方 LINE：@419zbhxy<br>英文助攻隊 Score Rescue</p></div>`;
  return { subject, text, html };
}

/**
 * 寄送順序（12/20 審查：寄出成功但紀錄失敗時不得重寄；寄送失敗要能重試）
 *   1. deps.claim(row)  先登記（ent_reminders 寫入 status='sending'；主鍵相同代表別人已登記 → 回 false，跳過）
 *   2. deps.send(mail)  寄信
 *   3. deps.markSent(row) 改成 status='sent'
 *   寄送失敗 → deps.release(row) 刪除登記，下次執行會重試（刪除也失敗就保留登記：寧可漏寄一次，不重寄）。
 *   寄出成功但第 3 步失敗 → 登記保留為 sending，不會再列入待寄（不重寄），結果列為 sentUnmarked 供檢查。
 * deps.due() → [{email,family,ends_at,kind,days_left}]（資料庫 ent_due_reminders；已登記的不列入）
 * dryRun：只列出會寄的信，不登記、不寄。max：單次最多寄幾封（避免超過免費額度）。
 */
export async function runReminders(deps, { dryRun = true, max = 200 } = {}) {
  // 相容第一版的呼叫方式（只給 log）：log＝寄出後記錄。正式的 Edge Function 一律提供 claim／markSent／release。
  const claim = deps.claim || (async () => true);
  const markSent = deps.markSent || deps.log;
  const release = deps.release || (async () => {});
  const due = await deps.due();
  const out = { due: due.length, sent: 0, failed: 0, skipped: 0, claimedElsewhere: 0, sentUnmarked: 0, dryRun, items: [] };
  for (const r of due) {
    if (out.sent + out.failed >= max) { out.skipped++; continue; }
    const mail = reminderEmail(r);
    if (dryRun) { out.items.push({ family: r.family, kind: r.kind, subject: mail.subject }); continue; }
    const key = { email: r.email, family: r.family, ends_at: r.ends_at, kind: r.kind };
    let claimed = false;
    try { claimed = await claim(key); } catch (e) { out.failed++; out.items.push({ family: r.family, kind: r.kind, error: 'claim: ' + String(e && e.message || e).slice(0, 160) }); continue; }
    if (!claimed) { out.claimedElsewhere++; continue; }
    try {
      await deps.send({ to: r.email, ...mail });
    } catch (e) {
      out.failed++;
      out.items.push({ family: r.family, kind: r.kind, error: String(e && e.message || e).slice(0, 200) });
      try { await release(key); } catch { /* 保留登記：不重寄 */ }
      continue;
    }
    out.sent++;
    try { await markSent(key); } catch { out.sentUnmarked++; }
  }
  return out;
}
