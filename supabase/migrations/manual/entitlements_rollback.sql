-- 回滾 20261218000000_entitlements.sql（多產品與有效期限）。管理者在 SQL Editor 整份執行（單一交易，任何一步失敗全部取消）。
-- 回滾後的狀態＝#108 版本：paid_users 恢復為資料表、付款開通與退款恢復 #108 原版（永久方案）、權限檢查恢復兩個參數版。
-- 另外要做：Edge Function ecpay-create／ecpay-notify／paid-content 換回 #108 版本；網站換回前一版。
--
-- 原則（12/20 審查要求）
--   1. 保留全部訂單、退款與審查紀錄：orders 的資料與欄位、審查狀態一律不動（審查狀態的允許值維持新版的超集合，
--      possible_duplicate、upgrade_invalid、needs_manual 都能留著）。
--   2. 不恢復已撤銷的資格：回滾後的 paid_users＝回滾當下「仍有效」的多益資格，已退款、已撤銷、已到期的一律不放回。
--   3. 資料保留：products、product_grants、entitlements、ent_reminders 原樣保留作為紀錄（不再被程式使用），並另存一份備份。
--   4. 回滾後才付款的期間制／升級訂單（回滾前建立、ATM 晚付款）：不自動開永久，標記 needs_manual 交由老師處理。
-- 已知限制：#108 只有永久方案，回滾當下仍有效的期間制會員會先放進 paid_users（寧可多給、不可漏給），
--   清單另存在 ent_rollback_bak.period_members，到期時需人工 delete。
-- 回滾後要再前滾：直接再執行一次 20261218000000_entitlements.sql（可重複執行，不會重複轉入資格）。
begin;

-- 0) 前置檢查
do $chk$
begin
  if not exists (select 1 from pg_views where schemaname = 'public' and viewname = 'paid_users') then
    raise exception 'paid_users is not the entitlements view: nothing to roll back (or already rolled back)';
  end if;
  if to_regclass('public.paid_users_legacy') is null then
    raise exception 'paid_users_legacy missing: cannot roll back safely';
  end if;
end $chk$;

-- 1) 備份（每次回滾各存一份，表名帶時間）
create schema if not exists ent_rollback_bak;
do $bak$
declare ts text := to_char(clock_timestamp() at time zone 'Asia/Taipei', 'YYYYMMDD_HH24MISS');
begin
  execute format('create table ent_rollback_bak.%I as select * from public.entitlements', 'entitlements_' || ts);
  execute format('create table ent_rollback_bak.%I as select * from public.orders', 'orders_' || ts);
  execute format('create table ent_rollback_bak.%I as select * from public.paid_users_legacy', 'paid_users_legacy_' || ts);
  execute format('create table ent_rollback_bak.%I as select * from public.products', 'products_' || ts);
end $bak$;
create table if not exists ent_rollback_bak.period_members (email text, ends_at timestamptz, rolled_back_at timestamptz default now());
insert into ent_rollback_bak.period_members (email, ends_at)
select v.email, v.ends_at from public.paid_users v where not v.permanent;

-- 2) 舊名單＝目前仍有效的多益資格（不恢復已撤銷）
delete from public.paid_users_legacy l
 where not exists (select 1 from public.paid_users v where v.email = lower(trim(l.email)));
insert into public.paid_users_legacy (email, note)
select v.email,
       case when v.permanent then
              coalesce((select 'ecpay:' || e.order_no from public.entitlements e
                         join public.orders o on o.trade_no = e.order_no
                        where e.email = v.email and e.family = 'toeic' and e.kind = 'permanent' and e.revoked_at is null
                          and coalesce(o.payment_type, '') <> 'manual_transfer' and e.source not like 'retained-after-refund:%'
                        order by e.id limit 1),
                       'rollback-permanent:' || v.note)
            else 'rollback-period until ' || to_char(v.ends_at at time zone 'Asia/Taipei', 'YYYY-MM-DD') || ': ' || v.note
       end
  from public.paid_users v
 where not exists (select 1 from public.paid_users_legacy l where lower(trim(l.email)) = v.email);

-- 3) 檢視表 → 原資料表
drop view public.paid_users;                       -- 觸發器一併移除
drop function if exists public.paid_users_view_write();
alter table public.paid_users_legacy rename to paid_users;
drop policy if exists paid_select_own on public.paid_users;
create policy paid_select_own on public.paid_users for select to authenticated
  using (email = lower((auth.jwt() ->> 'email'::text)));
grant select on public.paid_users to authenticated;

-- 4) 付款開通：#108 原版＋回滾保護（期間制、通行證、升級訂單不自動開永久，標記 needs_manual）
create or replace function public.orders_grant_paid(p_trade_no text)
returns text
language plpgsql security invoker set search_path = ''
as $$
declare o public.orders; ins int; src text;
begin
  select * into o from public.orders where trade_no = p_trade_no for update;
  if not found then return 'no_order'; end if;
  if o.status <> 'paid' then return 'not_paid'; end if;
  if o.granted_at is not null then return 'already_granted'; end if;
  if coalesce(o.grant_kind, 'permanent') <> 'permanent' or coalesce(o.kind, 'new') = 'upgrade' then
    update public.orders set review = coalesce(review, 'needs_manual'), granted_at = now(), updated_at = now() where trade_no = o.trade_no;
    return 'needs_manual';
  end if;
  insert into public.paid_users (email, note) values (o.email, 'ecpay:' || o.trade_no)
  on conflict (email) do nothing;
  get diagnostics ins = row_count;
  if ins = 0 then
    select p.note into src from public.paid_users p where p.email = o.email;
    if src is distinct from 'ecpay:' || o.trade_no then
      update public.orders set review = 'duplicate_payment' where trade_no = o.trade_no and review is null;
    end if;
  end if;
  update public.orders set granted_at = now(), updated_at = now() where trade_no = o.trade_no;
  return case when ins = 1 then 'granted' else 'already_member' end;
end $$;
revoke execute on function public.orders_grant_paid(text) from public, anon, authenticated;
grant execute on function public.orders_grant_paid(text) to service_role;

-- 5) 退款標記：#108 原版（只撤銷確實來自這筆已退款線上訂單的資格）
drop function if exists public.orders_mark_refunded(text, boolean);
create function public.orders_mark_refunded(p_trade_no text, p_revoke boolean default true)
returns table (trade_no text, email text, revoked boolean, kept_reason text)
language plpgsql security invoker set search_path = ''
as $$
declare o public.orders; em text; src text; did boolean := false; why text := null;
begin
  select x.email into em from public.orders x where x.trade_no = p_trade_no;
  if em is null then raise exception 'order % is not paid (or not found)', p_trade_no; end if;
  perform 1 from public.orders x where x.email = em order by x.trade_no for update;
  perform 1 from public.paid_users p where p.email = em for update;

  update public.orders set status = 'refunded', refunded_at = now(), updated_at = now()
   where orders.trade_no = p_trade_no and status = 'paid'
  returning * into o;
  if not found then raise exception 'order % is not paid (or not found)', p_trade_no; end if;

  select p.note into src from public.paid_users p where p.email = o.email;
  if not p_revoke then
    why := 'revoke_not_requested';
    update public.paid_users p set note = 'retained-after-refund:' || o.trade_no || ' (' || p.note || ')'
     where p.email = o.email and p.note like 'ecpay:%';
  elsif src is null then
    why := 'not_a_member';
  elsif exists (select 1 from public.orders x where x.email = o.email and x.status = 'paid') then
    why := 'other_paid_order';
  elsif not exists (select 1 from public.orders x
                     where x.email = o.email and x.status = 'refunded' and src = 'ecpay:' || x.trade_no) then
    why := 'other_purchase_source';
  else
    delete from public.paid_users p where p.email = o.email;
    did := true;
  end if;
  return query select o.trade_no, o.email, did, why;
end $$;
revoke execute on function public.orders_mark_refunded(text, boolean) from public, anon, authenticated, service_role;

-- 6) 付費內容權限：#108／#109 原版（兩個參數，查 paid_users）
drop function if exists public.paid_access_check(uuid, uuid, text);
drop function if exists public.paid_access_check(uuid, uuid);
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

-- 7) 移除只屬於新版的函式（資料表保留）
drop function if exists public.ent_grant_manual(text, text, text);
drop function if exists public.ent_grant_manual(text, text, text, boolean);
drop function if exists public.ent_due_reminders(timestamptz);
drop function if exists public.ent_start_trial(text);
drop function if exists public.order_quote(text, text, boolean);
drop function if exists public.ent_rechain(text, text, timestamptz);
drop function if exists public.ent_add(text, text, text, text, integer, timestamptz, text, text, timestamptz);

-- 8) 結果檢查：任何不符就整份取消
do $post$
declare bad int;
begin
  if (select c.relkind from pg_class c where c.oid = 'public.paid_users'::regclass) <> 'r' then raise exception 'paid_users is not a table'; end if;
  select count(*) into bad from pg_proc p where p.pronamespace = 'public'::regnamespace
     and p.proname in ('orders_grant_paid', 'orders_mark_refunded', 'paid_access_check')
     and (pg_get_functiondef(p.oid) ilike '%public.products%' or pg_get_functiondef(p.oid) ilike '%public.entitlements%');
  if bad > 0 then raise exception 'restored functions still reference products/entitlements'; end if;
end $post$;

commit;
