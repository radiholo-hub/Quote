// 測試專案限定：付款通知與退款「同時」發生的驗收（舊版會誤刪資格、新版不會）。
// 情境：會員靠訂單 A 開通；同時：老師退款 A（要撤銷）＋ 同一會員的訂單 B 付款成功通知抵達。
// 正確結果：B 已付款 → 會員必須仍有資格（來源 ecpay:B）。
// 用測試專案暫時函式 zz_test_refund_{old,new}_paused（在判斷撤銷前停 2 秒，讓付款通知確實插進來）。執行後停用。
import { createClient } from 'npm:@supabase/supabase-js@2';
const env = (k: string) => Deno.env.get(k) ?? '';
const j = (b: unknown, s = 200) => new Response(JSON.stringify(b, null, 1), { status: s, headers: { 'Content-Type': 'application/json' } });
const sleep = (ms: number) => new Promise((r) => setTimeout(r, ms));

Deno.serve(async () => {
  if (env('ECPAY_ENV') !== 'stage') return j({ error: 'stage_only' }, 403);
  const a = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const uid = (await a.auth.admin.listUsers({ page: 1, perPage: 1 })).data.users[0].id;
  const out: Record<string, unknown>[] = [];
  for (const version of ['old', 'new']) {
    const email = `race-${version}-${Date.now()}@example.com`;
    const A = `SRRACE${version.toUpperCase()}A${Date.now() % 100000}`, B = `SRRACE${version.toUpperCase()}B${Date.now() % 100000}`;
    try {
      await a.from('paid_users').insert({ email, note: `ecpay:${A}` });
      await a.from('orders').insert([{ trade_no: A, user_id: uid, email, plan: 'full', amount: 499, status: 'paid', granted_at: new Date().toISOString() },
                                     { trade_no: B, user_id: uid, email, plan: 'full', amount: 499, status: 'pending' }]);
      const notify = async () => {
        await sleep(500);                                   // 退款已開始、正在判斷時，付款通知抵達
        const t0 = Date.now();
        const up = await a.from('orders').update({ status: 'paid', paid_at: new Date().toISOString() }).eq('trade_no', B).eq('status', 'pending').select('trade_no');
        const waited = Date.now() - t0;
        let grant: unknown;
        if (version === 'old') {                            // 舊版 notify：分開寫付費名單（已存在就略過）＋開通時間
          await a.from('paid_users').upsert({ email, note: `ecpay:${B}` }, { onConflict: 'email', ignoreDuplicates: true });
          await a.from('orders').update({ granted_at: new Date().toISOString() }).eq('trade_no', B).is('granted_at', null);
          grant = 'upsert(ignoreDuplicates)';
        } else {
          grant = (await a.rpc('orders_grant_paid', { p_trade_no: B })).data;
        }
        return { set_paid: !!up.data?.length, waited_ms: waited, grant };
      };
      const [refund, n] = await Promise.all([a.rpc(`zz_test_refund_${version}_paused`, { p_trade_no: A }), notify()]);
      const member = (await a.from('paid_users').select('note').eq('email', email).maybeSingle()).data;
      const orders = (await a.from('orders').select('trade_no,status,granted_at').in('trade_no', [A, B])).data;
      out.push({ version, refund: refund.data ?? refund.error?.message, notify: n,
                 B_status: orders?.find((o) => o.trade_no === B)?.status, member_after: member?.note ?? null,
                 correct: !!member && orders?.find((o) => o.trade_no === B)?.status === 'paid' });
    } catch (e) {
      out.push({ version, error: String((e as Error).message) });
    } finally {
      await a.from('orders').delete().in('trade_no', [A, B]);
      await a.from('paid_users').delete().eq('email', email);
    }
  }
  return j({ out });
});
