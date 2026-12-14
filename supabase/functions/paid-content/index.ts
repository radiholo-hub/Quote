// 付費教材下載（每次即時驗證登入＋付費資格；回應不可快取）
// GET /functions/v1/paid-content?f=listening-paid.json
//   Authorization: Bearer <會員登入 token>
// 200 檔案內容／401 未登入或登入已失效／403 沒有付費資格／404 不在白名單
import { createClient } from 'npm:@supabase/supabase-js@2';
import { BUCKET, handlePaid } from '../_shared/paid.js';

const env = (k: string, d = '') => Deno.env.get(k) ?? d;
const ALLOWED = env('PAID_ALLOWED_ORIGINS', 'https://radiholo-hub.github.io,https://sr-lis-test.pages.dev')
  .split(',').map((s) => s.trim()).filter(Boolean);

const admin = createClient(env('SUPABASE_URL'), env('SUPABASE_SERVICE_ROLE_KEY'), {
  auth: { persistSession: false, autoRefreshToken: false },
});

Deno.serve(async (req) => {
  const r = await handlePaid(req, {
    allowed: ALLOWED,
    getUser: async (jwt: string) => {
      const { data, error } = await admin.auth.getUser(jwt);
      return error || !data?.user ? null : { id: data.user.id };
    },
    check: async (uid: string, sid: string) => {
      const { data, error } = await admin.rpc('paid_access_check', { p_uid: uid, p_sid: sid });
      if (error) throw new Error('check: ' + error.message);
      return Array.isArray(data) ? data[0] : data;
    },
    download: async (path: string) => {
      const { data, error } = await admin.storage.from(BUCKET).download(path);
      if (error || !data) return null;
      return new Uint8Array(await data.arrayBuffer());
    },
  });
  // 記錄結果供驗收；不記 Email、不記 token
  console.log(JSON.stringify({ paid_content: r.outcome, uid: (r as { uid?: string }).uid ?? null, error: (r as { error?: string }).error ?? null }));
  return r.response;
});
