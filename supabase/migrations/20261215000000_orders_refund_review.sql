-- 訂單：退款狀態與待處理標記（重複付款）
-- review = 'duplicate_payment'：付款成功時這個 Email 已有完整方案 → 老師在綠界後台退款後，用 orders_mark_refunded 標記。
alter table public.orders add column if not exists review text check (review is null or review in ('duplicate_payment'));
alter table public.orders add column if not exists refunded_at timestamptz;
alter table public.orders drop constraint if exists orders_status_check;
alter table public.orders add constraint orders_status_check
  check (status in ('pending','paid','failed','amount_mismatch','refunded'));

-- 退款後標記（只能由老師在 Supabase SQL Editor 執行；網頁與 Edge Function 都不能呼叫）。
-- 綠界退款本身在綠界廠商後台操作；這裡只更新我們的紀錄。
-- p_revoke = true：同時撤銷付費資格（這個 Email 沒有其他「已付款、未退款」的訂單時才撤銷）。
-- 撤銷後，綠界重送這筆的付款通知也不會恢復資格（訂單已是 refunded）。
create or replace function public.orders_mark_refunded(p_trade_no text, p_revoke boolean default true)
returns table (trade_no text, email text, revoked boolean)
language plpgsql security invoker set search_path = ''
as $$
declare o public.orders; did boolean := false;
begin
  update public.orders set status = 'refunded', refunded_at = now(), updated_at = now()
   where orders.trade_no = p_trade_no and status = 'paid'
  returning * into o;
  if not found then raise exception 'order % is not paid (or not found)', p_trade_no; end if;
  if p_revoke and not exists (select 1 from public.orders x where x.email = o.email and x.status = 'paid') then
    delete from public.paid_users p where p.email = o.email;
    did := found;
  end if;
  return query select o.trade_no, o.email, did;
end $$;
revoke execute on function public.orders_mark_refunded(text, boolean) from public, anon, authenticated, service_role;
