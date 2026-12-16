// 測試專案限定：撤銷即時生效的自動驗收（端對端，經由真正的 paid-content HTTP 端點）
// 流程：建立臨時測試會員 → 取得真實登入 token → 加入付費名單 → 下載(200)
//       → 撤銷 → 立刻連續下載（量測毫秒，預期全部 403）→ 恢復 → 下載(200)
//       → 伺服器端登出這個工作階段 → 同一 token 下載（預期 401）→ 刪除臨時會員與名單
// 不寄任何信（generateLink 只產生連結不寄送），只動臨時帳號，用完即停用本函式。
import { createClient } from 'npm:@supabase/supabase-js@2';
const env = (k: string) => Deno.env.get(k) ?? '';
const j = (b: unknown, s = 200) => new Response(JSON.stringify(b, null, 1), { status: s, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });

Deno.serve(async () => {
  if (env('ECPAY_ENV') !== 'stage') return j({ error: 'stage_only' }, 403);
  const url = env('SUPABASE_URL');
  const admin = createClient(url, env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const anon = createClient(url, env('SUPABASE_ANON_KEY'), { auth: { persistSession: false } });
  const email = `probe-${Date.now()}@example.com`;
  const log: unknown[] = [];
  let uid = '';
  const dl = async (token: string, label: string) => {
    const t0 = performance.now();
    const r = await fetch(`${url}/functions/v1/paid-content?f=listening-paid.json&probe=${encodeURIComponent(label)}`, {
      headers: { Authorization: `Bearer ${token}`, apikey: env('SUPABASE_ANON_KEY'), Origin: 'https://sr-lis-test.pages.dev' },
    });
    const body = await r.arrayBuffer();
    const row = { label, at: new Date().toISOString(), status: r.status, bytes: body.byteLength, ms: Math.round(performance.now() - t0), cache_control: r.headers.get('cache-control'), cf_cache: r.headers.get('cf-cache-status') };
    log.push(row);
    return row;
  };
  try {
    const cu = await admin.auth.admin.createUser({ email, email_confirm: true });
    if (cu.error) throw new Error('createUser ' + cu.error.message);
    uid = cu.data.user.id;
    const gl = await admin.auth.admin.generateLink({ type: 'magiclink', email });
    if (gl.error) throw new Error('generateLink ' + gl.error.message);
    const v = await anon.auth.verifyOtp({ type: 'magiclink', token_hash: gl.data.properties.hashed_token });
    if (v.error || !v.data.session) throw new Error('verifyOtp ' + (v.error?.message ?? 'no session'));
    const token = v.data.session.access_token;

    await dl(token, '1_unpaid');
    let e = (await admin.from('paid_users').insert({ email, note: 'probe' })).error; if (e) throw e;
    await dl(token, '2_paid');
    await dl(token, '2_paid_again');
    const tRevoke = new Date().toISOString();
    e = (await admin.from('paid_users').delete().eq('email', email)).error; if (e) throw e;
    log.push({ label: 'REVOKED', at: tRevoke });
    for (let i = 1; i <= 5; i++) await dl(token, `3_after_revoke_${i}`);
    e = (await admin.from('paid_users').insert({ email, note: 'probe-restore' })).error; if (e) throw e;
    log.push({ label: 'RESTORED', at: new Date().toISOString() });
    await dl(token, '4_after_restore');
    const so = await admin.auth.admin.signOut(token, 'local');
    log.push({ label: 'SIGNED_OUT', at: new Date().toISOString(), error: so.error?.message ?? null });
    await dl(token, '5_same_token_after_logout');
  } catch (err) {
    log.push({ error: String((err as Error)?.message ?? err) });
  } finally {
    await admin.from('paid_users').delete().eq('email', email);
    if (uid) await admin.auth.admin.deleteUser(uid);
    log.push({ label: 'CLEANED', user_deleted: !!uid });
  }
  return j({ email, log });
});
