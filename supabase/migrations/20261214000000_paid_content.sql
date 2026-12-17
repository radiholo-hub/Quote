-- 付費教材改由 Edge Function 下載（每次即時驗證，回應不可快取）
-- 1) 私有儲存桶 paid-content：沒有任何 RLS 規則 → 只有伺服器（service_role）讀得到，
--    瀏覽器無法直接用儲存桶網址下載，也就不會有 CDN 快取的授權副本。
insert into storage.buckets (id, name, public) values ('paid-content', 'paid-content', false)
on conflict (id) do nothing;

-- 2) 即時資格查詢：登入工作階段仍有效（登出／被踢出即失效）＋目前 Email 仍在付費名單。
--    只給 service_role 執行，網頁端呼叫不到。
create or replace function public.paid_access_check(p_uid uuid, p_sid uuid)
returns table (session_ok boolean, paid boolean)
language sql stable security definer set search_path = ''
as $$
  select
    exists (select 1 from auth.sessions s
             where s.id = p_sid and s.user_id = p_uid
               and (s.not_after is null or s.not_after > now())),
    exists (select 1 from auth.users u
              join public.paid_users p on p.email = lower(trim(u.email))
             where u.id = p_uid and u.deleted_at is null
               and (u.banned_until is null or u.banned_until < now()));
$$;
revoke all on function public.paid_access_check(uuid, uuid) from public, anon, authenticated;
grant execute on function public.paid_access_check(uuid, uuid) to service_role;
