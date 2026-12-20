// 到期提醒信（每天執行一次）。部署時關閉 JWT 驗證，改用 x-cron-secret 標頭比對 REMIND_CRON_SECRET。
// 環境變數：
//   REMIND_CRON_SECRET  呼叫用的密語（排程工作帶在標頭）；未設定 → 一律拒絕
//   REMIND_DRY_RUN      預設 'true'：只列出會寄的信，不寄、不記錄；確認後改 'false' 才真的寄
//   BREVO_API_KEY       Brevo 交易信 API 金鑰（免費額度每天 300 封）
//   REMIND_FROM         寄件人 Email（需在 Brevo 驗證過），例如 scorerescue.tw@gmail.com
// 排程：見 supabase/migrations/manual/entitlement_remind_cron.sql（需老師核准後才在正式專案執行）。
import { createClient } from 'npm:@supabase/supabase-js@2';
import { runReminders } from '../_shared/remind.js';

const env = (k: string, d = '') => Deno.env.get(k) ?? d;

function same(a: string, b: string) {
  if (!a || a.length !== b.length) return false;
  let x = 0; for (let i = 0; i < a.length; i++) x |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return x === 0;
}

Deno.serve(async (req) => {
  const secret = env('REMIND_CRON_SECRET');
  if (req.method !== 'POST' || !secret || !same(req.headers.get('x-cron-secret') || '', secret))
    return new Response(JSON.stringify({ error: 'forbidden' }), { status: 403, headers: { 'Content-Type': 'application/json' } });

  const dryRun = env('REMIND_DRY_RUN', 'true') !== 'false';
  const admin = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  try {
    const out = await runReminders({
      due: async () => {
        const { data, error } = await admin.rpc('ent_due_reminders');
        if (error) throw new Error('due: ' + error.message);
        return data || [];
      },
      send: async ({ to, subject, text, html }) => {
        const key = env('BREVO_API_KEY'), from = env('REMIND_FROM');
        if (!key || !from) throw new Error('mail not configured');
        const r = await fetch('https://api.brevo.com/v3/smtp/email', {
          method: 'POST',
          headers: { 'api-key': key, 'Content-Type': 'application/json', accept: 'application/json' },
          body: JSON.stringify({ sender: { name: '英文助攻隊 Score Rescue', email: from }, to: [{ email: to }],
                                 subject, textContent: text, htmlContent: html }),
        });
        if (!r.ok) throw new Error('brevo ' + r.status);
      },
      // 先登記：主鍵衝突（已登記）回 false
      claim: async (row) => {
        const { error } = await admin.from('ent_reminders').insert({ ...row, status: 'sending' });
        if (!error) return true;
        if (error.code === '23505') return false;
        throw new Error('claim: ' + error.message);
      },
      markSent: async (row) => {
        const { error } = await admin.from('ent_reminders').update({ status: 'sent', sent_at: new Date().toISOString() })
          .eq('email', row.email).eq('family', row.family).eq('ends_at', row.ends_at).eq('kind', row.kind);
        if (error) throw new Error('markSent: ' + error.message);
      },
      release: async (row) => {
        const { error } = await admin.from('ent_reminders').delete()
          .eq('email', row.email).eq('family', row.family).eq('ends_at', row.ends_at).eq('kind', row.kind).eq('status', 'sending');
        if (error) throw new Error('release: ' + error.message);
      },
    }, { dryRun });
    // 記錄結果；不記 Email
    console.log(JSON.stringify({ entitlement_remind: { due: out.due, sent: out.sent, failed: out.failed, skipped: out.skipped, claimedElsewhere: out.claimedElsewhere, sentUnmarked: out.sentUnmarked, dryRun } }));
    return new Response(JSON.stringify(out), { status: 200, headers: { 'Content-Type': 'application/json' } });
  } catch (e) {
    console.log(JSON.stringify({ entitlement_remind: 'error', error: String((e as Error)?.message || e) }));
    return new Response(JSON.stringify({ error: 'server_error' }), { status: 500, headers: { 'Content-Type': 'application/json' } });
  }
});
