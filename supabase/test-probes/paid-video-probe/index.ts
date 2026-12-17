// 測試專案限定：影片票證＋分段下載（Range）端對端驗收
// 1) 把合成測試影片（彩色測試圖＋440Hz 音，非教材）放進私有儲存桶的 lesson4.mp4
// 2) 臨時會員：未付費要票證(403) → 付費要票證(200) → 分段請求 0-1／中段／尾段(206) → 整份(200)
//    → 撤銷 → 同一播放網址下一段(403) → 恢復(206) → 登出 → 同一播放網址(401) → 竄改票證(401)
// 3) 刪除臨時會員；完成後停用本函式
import { createClient } from 'npm:@supabase/supabase-js@2';
const env = (k: string) => Deno.env.get(k) ?? '';
const j = (b: unknown, s = 200) => new Response(JSON.stringify(b, null, 1), { status: s, headers: { 'Content-Type': 'application/json', 'Cache-Control': 'no-store' } });
const hex = async (u8: Uint8Array) => [...new Uint8Array(await crypto.subtle.digest('SHA-256', u8))].map((b) => b.toString(16).padStart(2, '0')).join('');

Deno.serve(async (req) => {
  if (env('ECPAY_ENV') !== 'stage') return j({ error: 'stage_only' }, 403);
  const url = env('SUPABASE_URL'), anonKey = env('SUPABASE_ANON_KEY');
  const admin = createClient(url, env('SUPABASE_SERVICE_ROLE_KEY'), { auth: { persistSession: false } });
  const anon = createClient(url, anonKey, { auth: { persistSession: false } });
  const log: unknown[] = [];
  let uid = '';
  const email = `probe-v-${Date.now()}@example.com`;
  try {
    const { b64 } = await req.json();
    const vid = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const up = await admin.storage.from('paid-content').upload('lesson4.mp4', vid, { contentType: 'video/mp4', cacheControl: '0', upsert: true });
    log.push({ label: 'UPLOAD_TEST_VIDEO', bytes: vid.length, sha256: await hex(vid), error: up.error?.message ?? null });
    const total = vid.length;

    const cu = await admin.auth.admin.createUser({ email, email_confirm: true }); if (cu.error) throw cu.error; uid = cu.data.user.id;
    const gl = await admin.auth.admin.generateLink({ type: 'magiclink', email }); if (gl.error) throw gl.error;
    const v = await anon.auth.verifyOtp({ type: 'magiclink', token_hash: gl.data.properties.hashed_token });
    if (!v.data.session) throw new Error('no session');
    const token = v.data.session.access_token;
    const fn = `${url}/functions/v1/paid-content`;
    const ticket = async (label: string) => {
      const r = await fetch(`${fn}?f=lesson4.mp4&mode=ticket`, { headers: { Authorization: `Bearer ${token}`, apikey: anonKey, Origin: 'https://sr-lis-test.pages.dev' } });
      const body = await r.json().catch(() => ({}));
      log.push({ label, status: r.status, cache_control: r.headers.get('cache-control'), has_url: !!body.url });
      return body.url as string | undefined;
    };
    const part = async (u: string, range: string | null, label: string, expect?: Uint8Array) => {
      const t0 = performance.now();
      const r = await fetch(u, { headers: range ? { Range: range } : {} });   // 模擬 <video>：不帶 Origin、不帶登入
      const b = new Uint8Array(await r.arrayBuffer());
      log.push({ label, at: new Date().toISOString(), range, status: r.status, bytes: b.length, content_range: r.headers.get('content-range'), accept_ranges: r.headers.get('accept-ranges'), type: r.headers.get('content-type'), cache_control: r.headers.get('cache-control'), cf_cache: r.headers.get('cf-cache-status'), match: expect ? (await hex(b)) === (await hex(expect)) : undefined, ms: Math.round(performance.now() - t0) });
    };

    await ticket('1_unpaid_ticket');
    let e = (await admin.from('paid_users').insert({ email, note: 'probe' })).error; if (e) throw e;
    const u = await ticket('2_paid_ticket'); if (!u) throw new Error('no ticket url');
    await part(u, 'bytes=0-1', '3_range_first2', vid.slice(0, 2));
    await part(u, `bytes=${Math.floor(total / 2)}-${Math.floor(total / 2) + 4095}`, '3_range_middle', vid.slice(Math.floor(total / 2), Math.floor(total / 2) + 4096));
    await part(u, `bytes=${total - 500}-`, '3_range_tail', vid.slice(total - 500));
    await part(u, null, '3_full', vid);
    e = (await admin.from('paid_users').delete().eq('email', email)).error; if (e) throw e;
    log.push({ label: 'REVOKED', at: new Date().toISOString() });
    await part(u, 'bytes=4096-8191', '4_same_url_after_revoke');
    await ticket('4_ticket_after_revoke');
    e = (await admin.from('paid_users').insert({ email, note: 'probe-restore' })).error; if (e) throw e;
    log.push({ label: 'RESTORED', at: new Date().toISOString() });
    await part(u, 'bytes=4096-8191', '5_same_url_after_restore', vid.slice(4096, 8192));
    const tampered = u.replace(/t=([^&]+)/, (_m, t) => 't=' + t.slice(0, -3) + (t.endsWith('AAA') ? 'BBB' : 'AAA'));
    await part(tampered, 'bytes=0-1', '6_tampered_ticket');
    await part(u.replace('f=lesson4.mp4', 'f=lesson5.mp4'), 'bytes=0-1', '6_ticket_for_other_file');
    await admin.auth.admin.signOut(token, 'local');
    log.push({ label: 'SIGNED_OUT', at: new Date().toISOString() });
    await part(u, 'bytes=0-1', '7_same_url_after_logout');
  } catch (err) {
    log.push({ error: String((err as Error)?.message ?? err) });
  } finally {
    await admin.from('paid_users').delete().eq('email', email);
    if (uid) await admin.auth.admin.deleteUser(uid);
    log.push({ label: 'CLEANED' });
  }
  return j({ log });
});
