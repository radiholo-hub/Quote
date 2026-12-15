-- 訂單：退款狀態與待處理標記（重複付款）
-- review = 'duplicate_payment'：付款成功時這個 Email 已有完整方案 → 老師在綠界後台退款後，用 orders_mark_refunded 標記。
alter table public.orders add column if not exists review text check (review is null or review in ('duplicate_payment'));
alter table public.orders add column if not exists refunded_at timestamptz;
alter table public.orders drop constraint if exists orders_status_check;
alter table public.orders add constraint orders_status_check
  check (status in ('pending','paid','failed','amount_mismatch','refunded'));

-- 付款成功後開通（ecpay-notify 呼叫；只給 service_role）。
-- 在「同一筆訂單」的資料列鎖定下一次完成：確認訂單仍是 paid 且尚未開通 → 加入付費名單（已存在就不覆寫來源）
-- → 記錄開通時間；若付款前已是會員（來源不是這筆訂單）→ 標記待退款（review = duplicate_payment）。
-- 和 orders_mark_refunded 使用同一組資料列鎖，所以付款通知與退款同時發生時會依序執行，不會出現
-- 「訂單已付款但資格被刪」或「已退款訂單又被開通」。
create or replace function public.orders_grant_paid(p_trade_no text)
returns text
language plpgsql security invoker set search_path = ''
as $$
declare o public.orders; ins int; src text;
begin
  select * into o from public.orders where trade_no = p_trade_no for update;
  if not found then return 'no_order'; end if;
  if o.status <> 'paid' then return 'not_paid'; end if;          -- 例如已被退款：不開通
  if o.granted_at is not null then return 'already_granted'; end if;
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

-- 退款後標記（只能由老師在 Supabase SQL Editor 執行；網頁與 Edge Function 都不能呼叫）。
-- 綠界退款本身在綠界廠商後台操作；這裡只更新我們的紀錄。
-- p_revoke = true 時，只在「這個付費資格確實來自已退款的線上訂單」才撤銷；其他有效購買來源一律保留：
--   - 這個 Email 還有其他「已付款、未退款」的線上訂單 → 保留（other_paid_order）
--   - 付費名單的來源不是線上付款（人工轉帳、手動開通、指定保留等，note 不是 ecpay:訂單編號）→ 保留（other_purchase_source）
--     例：會員原本轉帳開通，之後又重複線上付款，退款那筆線上付款時，原本的轉帳資格不會被刪。
--   - 來源是另一筆線上訂單，但那筆不是已退款 → 保留（other_purchase_source）
--   - 不在付費名單 → 無需撤銷（not_a_member）
-- 資格來源（paid_users.note）的語意：
--   ecpay:<訂單>                 線上付款自動開通。只有在「這筆來源訂單已退款、而且沒有其他已付款訂單」時，退款才會自動撤銷。
--   其他任何內容（人工轉帳、手動開通、retained-after-refund:… 等）＝管理者管理的資格：任何退款都不會自動撤銷，
--   只能由管理者手動移除。
-- p_revoke = false＝管理者明確指定「保留這位會員的資格」：只要目前是線上付款來源（ecpay:任何訂單），
--   一律改記為 retained-after-refund:<這次退款的訂單> (<原來源>)，轉為管理者管理的永久資格。
--   之後其他訂單（包括原本開通的那筆）退款，都不會再撤銷。
-- 一開始鎖定這個 Email 的所有訂單與付費名單資料列（與 orders_grant_paid 同一組鎖），付款通知與退款同時發生時依序執行。
-- 撤銷後，綠界重送這筆的付款通知也不會恢復資格（訂單已是 refunded，orders_grant_paid 回 not_paid）。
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
    -- 記錄「指定保留」：目前若是線上付款來源（不論是哪一筆訂單開通的），轉為管理者管理的永久資格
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
