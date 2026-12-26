-- 指令 8（2026-12-26）補充：toeic_90 建單後商品下架或改價，已建立的訂單仍依建單快照開通（NT$499、90 天）。
-- 在測試專案執行；最後一定丟出例外 → 全部回滾。全部通過：X_TESTS_PASS: <案例數>；有失敗：X_TESTS_FAIL: <說明>
do $$
declare
  uid uuid := (select id from auth.users order by created_at limit 1);
  d interval := interval '1 day';
  fails text[] := '{}'; n int := 0; q record; r record; t text; e1 timestamptz;
begin
  -- X1 建單（快照）→ 商品下架並改成 999 元、200 天 → 付款 → 仍依快照開通 90 天，訂單金額 499
  n := n + 1;
  begin
    select * into q from public.order_quote('x1@test.local', 'toeic_90', false);
    if not q.ok or q.amount <> 499 or q.grant_days <> 90 then raise exception 'quote %', row_to_json(q); end if;
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_until, grant_families, item_title)
    values ('X1A', uid, 'x1@test.local', 'toeic_90', q.amount, 'pending', 'toeic_90', q.family, q.kind, q.grant_kind, q.grant_days, q.grant_until, q.grant_families, q.item);
    update public.products set active = false, price = 999, days = 200 where code = 'toeic_90';
    update public.orders set status = 'paid', paid_at = now() where trade_no = 'X1A';
    t := public.orders_grant_paid('X1A');
    select ends_at into e1 from public.paid_users where email = 'x1@test.local';
    if t <> 'granted' or e1 <> now() + 90 * d then raise exception 'grant % %', t, e1 - now(); end if;
    if (select amount || '/' || item_title from public.orders where trade_no = 'X1A') <> '499/Score Rescue 多益救分計畫' then
      raise exception 'snapshot changed'; end if;
  exception when others then fails := fails || ('X1: ' || sqlerrm); end;

  -- X2 下架後不能再建立新訂單（報價 no_product），人工開通也不行
  n := n + 1;
  begin
    select * into q from public.order_quote('x2@test.local', 'toeic_90', false);
    if q.ok or q.reason <> 'no_product' then raise exception 'quote after delist %', row_to_json(q); end if;
  exception when others then fails := fails || ('X2: ' || sqlerrm); end;

  -- X3 下架後的訂單仍可退款並撤銷資格
  n := n + 1;
  begin
    select * into r from public.orders_mark_refunded('X1A');
    if not r.revoked then raise exception 'refund %', row_to_json(r); end if;
    if exists (select 1 from public.paid_users where email = 'x1@test.local') then raise exception 'still paid'; end if;
  exception when others then fails := fails || ('X3: ' || sqlerrm); end;

  if array_length(fails, 1) is null then raise exception 'X_TESTS_PASS: %', n; end if;
  raise exception 'X_TESTS_FAIL: % of % failed | %', array_length(fails, 1), n, array_to_string(fails, ' | ');
end $$;
