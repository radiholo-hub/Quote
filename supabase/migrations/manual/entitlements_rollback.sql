-- 回滾 20261218000000_entitlements.sql（多產品與有效期限）。需管理者在 SQL Editor 執行；執行前先備份。
-- 回滾後：paid_users 恢復為原本的資料表，網站各頁照常查詢；付款開通與退款恢復 #108 原版（永久方案）。
-- 注意：回滾期間新增的期間制資格無法以永久名單表示 → 仍有效的多益資格一律補進 paid_users（note 標 rollback:），
--       寧可多給、不可漏給；期間制會員要到期時需人工移除（清單見步驟 1 的查詢結果）。
begin;

-- 1) 先把「目前有效、但不在舊名單」的多益資格補回舊名單（查詢結果請另存）
insert into public.paid_users_legacy (email, note)
select v.email, 'rollback:' || coalesce(v.note, '') || coalesce(' until ' || v.ends_at::text, '')
  from public.paid_users v
 where not exists (select 1 from public.paid_users_legacy l where l.email = v.email);

-- 2) paid_users 檢視表 → 原資料表
drop view public.paid_users;
drop function if exists public.paid_users_view_write();
alter table public.paid_users_legacy rename to paid_users;
create policy paid_select_own on public.paid_users for select to authenticated
  using (email = lower((auth.jwt() ->> 'email'::text)));
grant select on public.paid_users to authenticated;

-- 3) 付費內容權限檢查 → 原版（兩個參數）
drop function if exists public.paid_access_check(uuid, uuid, text);
create function public.paid_access_check(p_uid uuid, p_sid uuid)
returns table (session_ok boolean, paid boolean)
language sql stable security definer set search_path = '' as $$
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

-- 4) 新函式與資料表
drop function if exists public.ent_grant_manual(text, text, text);
drop function if exists public.ent_due_reminders(timestamptz);
drop function if exists public.ent_start_trial(text);
drop function if exists public.order_quote(text, text, boolean);
drop function if exists public.ent_rechain(text, text);
drop table if exists public.ent_reminders;
drop table if exists public.entitlements;
drop table if exists public.product_grants;
alter table public.orders drop constraint if exists orders_review_check;
alter table public.orders add constraint orders_review_check check (review is null or review in ('duplicate_payment'));
alter table public.orders drop column if exists base_order;
alter table public.orders drop column if exists kind;
alter table public.orders drop column if exists family;
alter table public.orders drop column if exists product_code;
drop table if exists public.products;

-- 5) 開通與退款函式：再執行一次 20261215000000_orders_refund_review.sql 裡的
--    orders_grant_paid 與 orders_mark_refunded 兩段（原版），並把 Edge Function 換回 #108 版本。
commit;
