-- 訂單：退款狀態與待處理標記（重複付款）
-- review = 'duplicate_payment'：付款成功時這個 Email 已有完整方案 → 老師在綠界後台退款後，用 orders_mark_refunded 標記。
alter table public.orders add column if not exists review text check (review is null or review in ('duplicate_payment'));
alter table public.orders add column if not exists refunded_at timestamptz;
alter table public.orders drop constraint if exists orders_status_check;
alter table public.orders add constraint orders_status_check
  check (status in ('pending','paid','failed','amount_mismatch','refunded'));

-- 退款後標記（只能由老師在 Supabase SQL Editor 執行；網頁與 Edge Function 都不能呼叫）。
-- 綠界退款本身在綠界廠商後台操作；這裡只更新我們的紀錄。
-- p_revoke = true 時，只在「這個付費資格確實來自已退款的線上訂單」才撤銷；其他有效購買來源一律保留：
--   - 這個 Email 還有其他「已付款、未退款」的線上訂單 → 保留（other_paid_order）
--   - 付費名單的來源不是線上付款（人工轉帳、手動開通等，note 不是 ecpay:訂單編號）→ 保留（other_purchase_source）
--     例：會員原本轉帳開通，之後又重複線上付款，退款那筆線上付款時，原本的轉帳資格不會被刪。
--   - 來源是另一筆線上訂單，但那筆不是已退款 → 保留（other_purchase_source）
--   - 不在付費名單 → 無需撤銷（not_a_member）
-- 撤銷後，綠界重送這筆的付款通知也不會恢復資格（訂單已是 refunded）。
drop function if exists public.orders_mark_refunded(text, boolean);
create function public.orders_mark_refunded(p_trade_no text, p_revoke boolean default true)
returns table (trade_no text, email text, revoked boolean, kept_reason text)
language plpgsql security invoker set search_path = ''
as $$
declare o public.orders; src text; did boolean := false; why text := null;
begin
  update public.orders set status = 'refunded', refunded_at = now(), updated_at = now()
   where orders.trade_no = p_trade_no and status = 'paid'
  returning * into o;
  if not found then raise exception 'order % is not paid (or not found)', p_trade_no; end if;

  if not p_revoke then
    why := 'revoke_not_requested';
  else
    select p.note into src from public.paid_users p where p.email = o.email;
    if not found then
      why := 'not_a_member';
    elsif exists (select 1 from public.orders x where x.email = o.email and x.status = 'paid') then
      why := 'other_paid_order';
    elsif src is null or not exists (select 1 from public.orders x
                                      where x.email = o.email and x.status = 'refunded' and src = 'ecpay:' || x.trade_no) then
      why := 'other_purchase_source';
    else
      delete from public.paid_users p where p.email = o.email;
      did := true;
    end if;
  end if;
  return query select o.trade_no, o.email, did, why;
end $$;
revoke execute on function public.orders_mark_refunded(text, boolean) from public, anon, authenticated, service_role;
