// 到期提醒（到期前 7 天、前 1 天）：中文 Email。資料庫函式 ent_due_reminders 找出該寄的人，
// 寄出成功才寫入 ent_reminders（寄過不重寄）；寄送失敗的下次執行會再試。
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
 * deps.due() → [{email,family,ends_at,kind,days_left}]
 * deps.send({to,subject,text,html})（失敗丟出錯誤）
 * deps.log(row)（寫入 ent_reminders；失敗丟出錯誤）
 * dryRun：只列出會寄的信，不寄、不記錄。max：單次最多寄幾封（避免超過免費額度）。
 */
export async function runReminders(deps, { dryRun = true, max = 200 } = {}) {
  const due = await deps.due();
  const out = { due: due.length, sent: 0, failed: 0, skipped: 0, dryRun, items: [] };
  for (const r of due) {
    if (out.sent + out.failed >= max) { out.skipped++; continue; }
    const mail = reminderEmail(r);
    if (dryRun) { out.items.push({ family: r.family, kind: r.kind, subject: mail.subject }); continue; }
    try {
      await deps.send({ to: r.email, ...mail });
      await deps.log({ email: r.email, family: r.family, ends_at: r.ends_at, kind: r.kind });
      out.sent++;
    } catch (e) {
      out.failed++;
      out.items.push({ family: r.family, kind: r.kind, error: String(e && e.message || e).slice(0, 200) });
    }
  }
  return out;
}
