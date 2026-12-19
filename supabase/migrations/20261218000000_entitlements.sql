-- 多產品與有效期限（期間制）最小版架構 — 老師 12/17 核准「方案 B：綠界上線前完成」
--
-- 設計重點
--   products       商品：價格、期限、是否上架都在這裡設定，調價或換方案不用改程式。
--   product_grants 商品開通哪些「產品系列」（toeic、gsat，未來 gept、cap；全站會員＝一個商品開通多個系列）。
--   entitlements   會員資格：每筆訂單一段。有效＝未撤銷、已開始、未到期（ends_at 為 null 表示永久）。
--                  期間制的各段依購買順序首尾相接（續購累加），退款撤銷一段後自動重新排列。
--   orders         新增商品代碼、產品系列、訂單類型（new／renew／upgrade／pass）、升級的原訂單。
--   paid_users     原資料表改名為 paid_users_legacy（凍結備份），同名改為「目前有效的多益資格」檢視表，
--                  網站各頁原本的付費查詢（select email from paid_users）不用改；管理者照舊 insert／delete 也可用。
-- 既有永久會員：全部轉為 toeic 永久資格（source = legacy:原備註），權益不變。
-- 新商品預設「未上架」；上架、調價只要更新 products。

-- ========== 1) 商品 ==========
create table if not exists public.products (
  code        text primary key check (code ~ '^[a-z0-9_]{2,40}$'),
  family      text not null check (family ~ '^[a-z0-9_]{2,20}$'),
  kind        text not null check (kind in ('period','permanent','pass','trial')),
  title       text not null,
  price       integer not null default 0 check (price >= 0),
  days        integer check (days is null or days between 1 and 3650),
  valid_until timestamptz,
  active      boolean not null default false,
  sort        integer not null default 0,
  note        text,
  updated_at  timestamptz not null default now(),
  constraint products_shape check (
    (kind in ('period','trial') and days is not null and valid_until is null) or
    (kind = 'permanent' and days is null and valid_until is null) or
    (kind = 'pass' and days is null and valid_until is not null))
);
alter table public.products enable row level security;
drop policy if exists products_read_active on public.products;
create policy products_read_active on public.products for select to anon, authenticated using (active);
revoke insert, update, delete, truncate on public.products from anon, authenticated;

create table if not exists public.product_grants (
  product_code text not null references public.products(code) on update cascade on delete cascade,
  family       text not null check (family ~ '^[a-z0-9_]{2,20}$'),
  primary key (product_code, family)
);
alter table public.product_grants enable row level security;
revoke all on public.product_grants from anon, authenticated;

-- 預設商品：只有現行的永久方案上架（與正式網站現況一致），期間制等老師確認售價後再上架
insert into public.products (code, family, kind, title, price, days, valid_until, active, sort, note) values
  ('toeic_full', 'toeic', 'permanent', '英文助攻隊 多益完整方案', 499, null, null, true, 30, '現行一次買斷方案'),
  ('toeic_90',   'toeic', 'period',    '英文助攻隊 多益 90 天衝刺版', 299, 90, null, false, 10, '暫定，未上架'),
  ('toeic_365',  'toeic', 'period',    '英文助攻隊 多益 365 天完整版', 499, 365, null, false, 20, '暫定，未上架'),
  ('gsat_trial', 'gsat',  'trial',     '學測英文 進階功能 30 天體驗', 0, 30, null, false, 90, '首次主動啟用起算，每帳號一次；未上架'),
  ('gsat_pass_117', 'gsat', 'pass',    '學測英文 117 學年度通行證', 399, null, '2028-01-31T23:59:59+08:00', false, 40, '到期日待確認考試日期；未上架')
on conflict (code) do nothing;
insert into public.product_grants (product_code, family) select code, family from public.products on conflict do nothing;

-- ========== 2) 會員資格 ==========
create table if not exists public.entitlements (
  id            bigint generated always as identity primary key,
  email         text not null check (email = lower(trim(email))),
  family        text not null,
  product_code  text references public.products(code) on update cascade,
  kind          text not null check (kind in ('period','permanent','pass','trial')),
  days          integer,
  bought_at     timestamptz not null default now(),
  starts_at     timestamptz not null default now(),
  ends_at       timestamptz,
  source        text not null,
  order_no      text references public.orders(trade_no),
  revoked_at    timestamptz,
  revoke_reason text,
  created_at    timestamptz not null default now(),
  check ((kind = 'permanent') = (ends_at is null))
);
create index if not exists entitlements_email_family_idx on public.entitlements (email, family);
create index if not exists entitlements_order_idx on public.entitlements (order_no);
alter table public.entitlements enable row level security;
drop policy if exists entitlements_select_own on public.entitlements;
create policy entitlements_select_own on public.entitlements for select to authenticated
  using (email = lower(trim(auth.jwt() ->> 'email')));
revoke insert, update, delete, truncate on public.entitlements from anon, authenticated;
revoke all on public.entitlements from anon;

-- ========== 3) 訂單欄位 ==========
alter table public.orders add column if not exists product_code text references public.products(code) on update cascade;
alter table public.orders add column if not exists family text;
alter table public.orders add column if not exists kind text check (kind is null or kind in ('new','renew','upgrade','pass'));
alter table public.orders add column if not exists base_order text references public.orders(trade_no);
update public.orders set product_code = 'toeic_full', family = 'toeic', kind = 'new' where product_code is null;
alter table public.orders drop constraint if exists orders_review_check;
alter table public.orders add constraint orders_review_check
  check (review is null or review in ('duplicate_payment','possible_duplicate','upgrade_invalid'));

-- ========== 4) 既有付費名單 → 永久資格；paid_users 改為檢視表 ==========
alter table public.paid_users rename to paid_users_legacy;
drop policy if exists paid_select_own on public.paid_users_legacy;
revoke all on public.paid_users_legacy from anon, authenticated;
insert into public.entitlements (email, family, product_code, kind, bought_at, starts_at, source, order_no)
select lower(trim(p.email)), 'toeic', 'toeic_full', 'permanent', p.created_at, p.created_at,
       'legacy:' || coalesce(p.note, ''),
       (select o.trade_no from public.orders o where p.note = 'ecpay:' || o.trade_no)
  from public.paid_users_legacy p;

-- 目前有效的多益資格（一人一列）。security_invoker：網頁身分只看得到自己的資格（entitlements 的 RLS）。
create view public.paid_users with (security_invoker = on) as
select e.email,
       string_agg(e.source, ', ' order by e.id) as note,
       bool_or(e.kind = 'permanent') as permanent,
       -- 到期日＝整串期間的最後一天（含已續購、排在後面的段落），不是目前這一段
       case when bool_or(e.kind = 'permanent') then null
            else (select max(f.ends_at) from public.entitlements f
                   where f.email = e.email and f.family = 'toeic' and f.revoked_at is null and f.ends_at > now()) end as ends_at
  from public.entitlements e
 where e.family = 'toeic' and e.revoked_at is null and e.starts_at <= now()
   and (e.ends_at is null or e.ends_at > now())
 group by e.email;
revoke all on public.paid_users from anon;
grant select on public.paid_users to authenticated;

-- 管理者照舊用 insert into paid_users (email, note) 手動開通（轉帳）→ 新增多益永久資格；
-- delete from paid_users where email=… → 撤銷「非線上訂單」的多益資格（線上訂單請用 orders_mark_refunded）。
create or replace function public.paid_users_view_write() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
  if tg_op = 'INSERT' then
    insert into public.entitlements (email, family, product_code, kind, source)
    values (lower(trim(new.email)), 'toeic', 'toeic_full', 'permanent', 'manual:' || coalesce(new.note, ''));
    return new;
  end if;
  update public.entitlements set revoked_at = now(), revoke_reason = 'manual_delete'
   where email = lower(trim(old.email)) and family = 'toeic' and revoked_at is null and order_no is null;
  return old;
end $$;
revoke execute on function public.paid_users_view_write() from public, anon, authenticated;
create trigger paid_users_view_write instead of insert or delete on public.paid_users
  for each row execute function public.paid_users_view_write();

-- ========== 5) 期間串接 ==========
-- 期間制各段依購買順序排列：開始＝max(購買時間, 前一段結束)，結束＝開始＋天數。
create or replace function public.ent_rechain(p_email text, p_family text) returns void
language plpgsql security invoker set search_path = '' as $$
declare r record; prev timestamptz := null; s timestamptz;
begin
  for r in select e.id, e.bought_at, e.days from public.entitlements e
            where e.email = p_email and e.family = p_family and e.kind = 'period' and e.revoked_at is null
            order by e.bought_at, e.id for update
  loop
    s := greatest(r.bought_at, coalesce(prev, r.bought_at));
    prev := s + make_interval(days => r.days);
    update public.entitlements set starts_at = s, ends_at = prev
     where id = r.id and (starts_at is distinct from s or ends_at is distinct from prev);
  end loop;
end $$;
revoke execute on function public.ent_rechain(text, text) from public, anon, authenticated;

-- ========== 6) 建單報價（ecpay-create 呼叫；金額一律由這裡決定） ==========
-- reason：ok｜already（已是永久會員／已有同一張通行證）｜no_product（不存在或未上架）｜no_upgrade_base（沒有可升級的方案）
create or replace function public.order_quote(p_email text, p_product text, p_upgrade boolean default false)
returns table (ok boolean, reason text, kind text, amount integer, family text, base_order text, item text)
language plpgsql stable security invoker set search_path = '' as $$
declare p public.products; em text := lower(trim(p_email)); has_active boolean; b record;
begin
  select * into p from public.products x where x.code = p_product;
  if not found or not p.active or p.kind = 'trial' or p.price <= 0
     or (p.kind = 'pass' and p.valid_until <= now()) then
    return query select false, 'no_product', null::text, null::int, null::text, null::text, null::text; return;
  end if;
  -- 這個商品開通的每個系列都已有永久資格 → 不需要再買
  if not exists (select 1 from public.product_grants g where g.product_code = p.code
                  and not exists (select 1 from public.entitlements e where e.email = em and e.family = g.family
                                    and e.kind = 'permanent' and e.revoked_at is null)) then
    return query select false, 'already', null::text, null::int, p.family, null::text, null::text; return;
  end if;
  if p.kind = 'pass' and exists (select 1 from public.entitlements e where e.email = em and e.product_code = p.code
                                   and e.revoked_at is null and e.ends_at > now()) then
    return query select false, 'already', null::text, null::int, p.family, null::text, null::text; return;
  end if;
  if p.kind <> 'period' then
    return query select true, 'ok', case when p.kind = 'pass' then 'pass' else 'new' end, p.price, p.family, null::text, p.title; return;
  end if;
  if not p_upgrade then
    select exists (select 1 from public.entitlements e where e.email = em and e.family = p.family and e.revoked_at is null
                    and e.kind in ('period','pass') and e.ends_at > now()) into has_active;
    return query select true, 'ok', case when has_active then 'renew' else 'new' end, p.price, p.family, null::text, p.title; return;
  end if;
  -- 升級：目前使用中的那一段、來自已付款線上訂單、天數比目標少、尚未升級過；差額＝目標現價－原訂單實付
  select o.trade_no, o.amount into b
    from public.entitlements e
    join public.orders o on o.trade_no = e.order_no and o.status = 'paid' and o.kind in ('new','renew')
    join public.products bp on bp.code = o.product_code and bp.kind = 'period' and bp.days < p.days
   where e.email = em and e.family = p.family and e.revoked_at is null and e.kind = 'period'
     and e.starts_at <= now() and e.ends_at > now()
     and not exists (select 1 from public.orders u where u.base_order = o.trade_no and u.status = 'paid')
   order by e.starts_at limit 1;
  if not found or p.price - b.amount <= 0 then
    return query select false, 'no_upgrade_base', null::text, null::int, p.family, null::text, null::text; return;
  end if;
  return query select true, 'ok', 'upgrade', p.price - b.amount, p.family, b.trade_no::text, p.title || '（升級補差額）';
end $$;
revoke execute on function public.order_quote(text, text, boolean) from public, anon, authenticated;
grant execute on function public.order_quote(text, text, boolean) to service_role;

-- ========== 7) 付款成功開通（取代 #108 的 orders_grant_paid） ==========
-- 回傳：granted｜granted_flagged（30 分鐘內同商品重複付款，照常累加但標記 possible_duplicate 待老師確認）
--       already_member（已是永久會員：不開通，標記 duplicate_payment 待退款）
--       upgrade_invalid（原訂單已退款或已到期：不開通，標記待退款）｜not_paid｜already_granted｜no_order
-- 同一個 Email 的開通、退款、體驗以 advisory lock 依序執行。
create or replace function public.orders_grant_paid(p_trade_no text)
returns text
language plpgsql security invoker set search_path = '' as $$
declare o public.orders; p public.products; b public.orders; base_days int; fam text; res text := 'granted';
begin
  select * into o from public.orders where trade_no = p_trade_no for update;
  if not found then return 'no_order'; end if;
  if o.status <> 'paid' then return 'not_paid'; end if;
  if o.granted_at is not null then return 'already_granted'; end if;
  perform pg_advisory_xact_lock(hashtext('ent:' || o.email));
  select * into p from public.products where code = coalesce(o.product_code, 'toeic_full');

  if not exists (select 1 from public.product_grants g where g.product_code = p.code
                  and not exists (select 1 from public.entitlements e where e.email = o.email and e.family = g.family
                                    and e.kind = 'permanent' and e.revoked_at is null)) then
    update public.orders set review = coalesce(review, 'duplicate_payment'), granted_at = now(), updated_at = now() where trade_no = o.trade_no;
    return 'already_member';
  end if;

  if o.kind = 'upgrade' then
    select * into b from public.orders where trade_no = o.base_order;
    select bp.days into base_days from public.products bp where bp.code = b.product_code;
    if b.status is distinct from 'paid' or base_days is null or p.days is null or p.days <= base_days
       or not exists (select 1 from public.entitlements e where e.order_no = b.trade_no and e.revoked_at is null and e.ends_at > now())
       or exists (select 1 from public.orders u where u.base_order = b.trade_no and u.trade_no <> o.trade_no
                    and u.status = 'paid' and u.granted_at is not null and u.review is distinct from 'upgrade_invalid') then
      update public.orders set review = coalesce(review, 'upgrade_invalid'), granted_at = now(), updated_at = now() where trade_no = o.trade_no;
      return 'upgrade_invalid';
    end if;
    -- 升級＝把差額天數接在整串期間的最後（與「原段改成較長方案」的到期日相同）
    insert into public.entitlements (email, family, product_code, kind, days, ends_at, source, order_no)
    values (o.email, o.family, p.code, 'period', p.days - base_days, now() + make_interval(days => p.days - base_days),
            'upgrade:' || o.trade_no, o.trade_no);
    perform public.ent_rechain(o.email, o.family);
  else
    if exists (select 1 from public.orders x where x.email = o.email and x.trade_no <> o.trade_no
                 and x.product_code = o.product_code and x.status = 'paid' and x.granted_at is not null
                 and abs(extract(epoch from x.created_at - o.created_at)) < 1800) then
      res := 'granted_flagged';
      update public.orders set review = coalesce(review, 'possible_duplicate') where trade_no = o.trade_no;
    end if;
    for fam in select g.family from public.product_grants g where g.product_code = p.code loop
      insert into public.entitlements (email, family, product_code, kind, days, ends_at, source, order_no)
      values (o.email, fam, p.code, p.kind, p.days,
              case p.kind when 'permanent' then null when 'pass' then p.valid_until else now() + make_interval(days => p.days) end,
              'order:' || o.trade_no, o.trade_no);
      if p.kind = 'period' then perform public.ent_rechain(o.email, fam); end if;
    end loop;
  end if;
  update public.orders set granted_at = now(), updated_at = now() where trade_no = o.trade_no;
  return res;
end $$;
revoke execute on function public.orders_grant_paid(text) from public, anon, authenticated;
grant execute on function public.orders_grant_paid(text) to service_role;

-- ========== 8) 退款標記（取代 #108 的 orders_mark_refunded；只能由管理者在 SQL Editor 執行） ==========
-- 只撤銷「這筆訂單」開通的那一段，其他訂單、轉帳、既有永久資格都不受影響；期間制後面的段落自動往前接。
-- p_revoke = false：只標記退款、保留這段資格（例如部分退款仍讓學員用完）。
-- 原訂單若有已開通的升級單，必須先退升級單（避免升級天數失去依據）。
drop function if exists public.orders_mark_refunded(text, boolean);
create function public.orders_mark_refunded(p_trade_no text, p_revoke boolean default true)
returns table (trade_no text, email text, revoked boolean, kept_reason text)
language plpgsql security invoker set search_path = '' as $$
declare o public.orders; em text; n int := 0; why text := null; fam text;
begin
  select x.email into em from public.orders x where x.trade_no = p_trade_no;
  if em is null then raise exception 'order % is not paid (or not found)', p_trade_no; end if;
  perform pg_advisory_xact_lock(hashtext('ent:' || em));
  if p_revoke and exists (select 1 from public.orders u where u.base_order = p_trade_no and u.status = 'paid'
                            and u.granted_at is not null and u.review is distinct from 'upgrade_invalid') then
    raise exception 'order % has a granted upgrade order; refund the upgrade order first', p_trade_no;
  end if;
  update public.orders set status = 'refunded', refunded_at = now(), updated_at = now()
   where orders.trade_no = p_trade_no and status = 'paid'
  returning * into o;
  if not found then raise exception 'order % is not paid (or not found)', p_trade_no; end if;

  if not p_revoke then
    why := 'revoke_not_requested';
    update public.entitlements e set source = 'retained-after-refund:' || e.source
     where e.order_no = o.trade_no and e.revoked_at is null and e.source not like 'retained-after-refund:%';
  else
    for fam in select distinct e.family from public.entitlements e where e.order_no = o.trade_no and e.revoked_at is null loop
      update public.entitlements e set revoked_at = now(), revoke_reason = 'refund:' || o.trade_no
       where e.order_no = o.trade_no and e.family = fam and e.revoked_at is null
         and e.source not like 'retained-after-refund:%';
      get diagnostics n = row_count;
      perform public.ent_rechain(o.email, fam);
    end loop;
    if n = 0 then why := 'nothing_to_revoke'; end if;
  end if;
  return query select o.trade_no, o.email, n > 0, why;
end $$;
revoke execute on function public.orders_mark_refunded(text, boolean) from public, anon, authenticated, service_role;

-- ========== 9) 付費內容權限（加產品系列；預設 toeic，舊呼叫方式照常） ==========
drop function if exists public.paid_access_check(uuid, uuid);
create function public.paid_access_check(p_uid uuid, p_sid uuid, p_family text default 'toeic')
returns table (session_ok boolean, paid boolean)
language sql stable security definer set search_path = '' as $$
  select
    exists (select 1 from auth.sessions s
             where s.id = p_sid and s.user_id = p_uid
               and (s.not_after is null or s.not_after > now())),
    exists (select 1 from auth.users u
              join public.entitlements e on e.email = lower(trim(u.email))
             where u.id = p_uid and u.deleted_at is null
               and (u.banned_until is null or u.banned_until < now())
               and e.family = p_family and e.revoked_at is null
               and e.starts_at <= now() and (e.ends_at is null or e.ends_at > now()));
$$;
revoke all on function public.paid_access_check(uuid, uuid, text) from public, anon, authenticated;
grant execute on function public.paid_access_check(uuid, uuid, text) to service_role;

-- ========== 10) 免費體驗（學測：首次主動啟用起算、每帳號一次、需已驗證 Email） ==========
create or replace function public.ent_start_trial(p_family text)
returns table (ok boolean, reason text, ends_at timestamptz)
language plpgsql security definer set search_path = '' as $$
declare uid uuid := auth.uid(); em text; p public.products; t timestamptz;
begin
  if uid is null then return query select false, 'login_required', null::timestamptz; return; end if;
  select lower(trim(u.email)) into em from auth.users u
   where u.id = uid and u.deleted_at is null and u.email_confirmed_at is not null;
  if em is null then return query select false, 'email_unverified', null::timestamptz; return; end if;
  select * into p from public.products x where x.family = p_family and x.kind = 'trial' and x.active order by x.sort limit 1;
  if not found then return query select false, 'no_trial', null::timestamptz; return; end if;
  perform pg_advisory_xact_lock(hashtext('ent:' || em));
  select max(e.ends_at) into t from public.entitlements e where e.email = em and e.family = p_family and e.kind = 'trial';
  if t is not null then return query select false, 'trial_used', t; return; end if;
  if exists (select 1 from public.entitlements e where e.email = em and e.family = p_family and e.revoked_at is null
              and e.starts_at <= now() and (e.ends_at is null or e.ends_at > now())) then
    return query select false, 'already_member', null::timestamptz; return;
  end if;
  insert into public.entitlements (email, family, product_code, kind, days, ends_at, source)
  values (em, p_family, p.code, 'trial', p.days, now() + make_interval(days => p.days), 'trial')
  returning entitlements.ends_at into t;
  return query select true, 'started', t;
end $$;
-- 學測網站目前不得修改，體驗功能也未上架：先不開放網頁呼叫。學測體驗上線時另行核准後再執行
--   grant execute on function public.ent_start_trial(text) to authenticated;
revoke execute on function public.ent_start_trial(text) from public, anon, authenticated;

-- ========== 11) 到期提醒（到期前 7 天、前 1 天各一封；寄過不重寄） ==========
create table if not exists public.ent_reminders (
  email   text not null,
  family  text not null,
  ends_at timestamptz not null,
  kind    text not null check (kind in ('d7','d1')),
  sent_at timestamptz not null default now(),
  primary key (email, family, ends_at, kind)
);
alter table public.ent_reminders enable row level security;
revoke all on public.ent_reminders from anon, authenticated;

-- 每人每系列的「最後到期日」（永久會員不提醒；續購後到期日改變，提醒會依新日期重新計算）
create or replace function public.ent_due_reminders(p_now timestamptz default now())
returns table (email text, family text, ends_at timestamptz, kind text, days_left integer)
language sql stable security invoker set search_path = '' as $$
  with c as (
    select e.email, e.family, max(e.ends_at) as ends_at, bool_or(e.kind = 'permanent') as perm
      from public.entitlements e
     where e.revoked_at is null and (e.ends_at is null or e.ends_at > p_now)
     group by e.email, e.family)
  select c.email, c.family, c.ends_at, 'd' || d.n, d.n
    from c cross join lateral (select ((c.ends_at at time zone 'Asia/Taipei')::date
                                       - (p_now at time zone 'Asia/Taipei')::date) as n) d
   where not c.perm and d.n in (7, 1)
     and not exists (select 1 from public.ent_reminders r where r.email = c.email and r.family = c.family
                       and r.ends_at = c.ends_at and r.kind = 'd' || d.n);
$$;
revoke execute on function public.ent_due_reminders(timestamptz) from public, anon, authenticated;
grant execute on function public.ent_due_reminders(timestamptz) to service_role;
grant select, insert on public.ent_reminders to service_role;

-- ========== 12) 轉帳等人工開通（管理者在 SQL Editor 執行；網頁與 Edge Function 都不能呼叫） ==========
-- 例：select * from public.ent_grant_manual('student@example.com', 'toeic_90', '轉帳 12/20 末五碼 12345');
-- 期間制會接在目前到期日之後；永久方案等同 insert into paid_users。
create or replace function public.ent_grant_manual(p_email text, p_product text, p_note text default '')
returns table (email text, family text, ends_at timestamptz)
language plpgsql security invoker set search_path = '' as $$
declare p public.products; em text := lower(trim(p_email)); fam text;
begin
  select * into p from public.products x where x.code = p_product;
  if not found or p.kind = 'trial' then raise exception 'unknown product %', p_product; end if;
  perform pg_advisory_xact_lock(hashtext('ent:' || em));
  for fam in select g.family from public.product_grants g where g.product_code = p.code loop
    insert into public.entitlements (email, family, product_code, kind, days, ends_at, source)
    values (em, fam, p.code, p.kind, p.days,
            case p.kind when 'permanent' then null when 'pass' then p.valid_until else now() + make_interval(days => p.days) end,
            'manual:' || coalesce(p_note, ''));
    if p.kind = 'period' then perform public.ent_rechain(em, fam); end if;
  end loop;
  return query select em, g.family, (select max(e.ends_at) from public.entitlements e
                                      where e.email = em and e.family = g.family and e.revoked_at is null)
                 from public.product_grants g where g.product_code = p.code;
end $$;
revoke execute on function public.ent_grant_manual(text, text, text) from public, anon, authenticated, service_role;
