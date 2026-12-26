-- 第一階段上架（Score Rescue 多益救分計畫 toeic_90：NT$499、90 天、一次付款）回歸測試（2026-12-26）。
-- 驗證「目前資料庫上的商品設定」本身：本檔不改任何商品資料，直接用套用 20261226053453_launch_b_90d 後的設定測。
-- 在測試專案執行；最後一定丟出例外 → 全部回滾，不留資料。每個案例各自執行並記錄結果，最後一次列出：
--   全部通過：LB_TESTS_PASS: <案例數>
--   有失敗：  LB_TESTS_FAIL: <失敗案例與說明>
do $$
declare
  uid uuid := (select id from auth.users order by created_at limit 1);
  d interval := interval '1 day';
  fails text[] := '{}'; n int := 0;
  r record; q record; t text; e1 timestamptz; e2 timestamptz; ok boolean; c int; j jsonb;
begin
  -- ---------- L1 商品設定：toeic 系列只有 toeic_90 上架，499 元、90 天、期間制、品名正確 ----------
  n := n + 1;
  begin
    if (select count(*) from public.products where family = 'toeic' and active) <> 1 then raise exception 'toeic active count'; end if;
    if not exists (select 1 from public.products where code = 'toeic_90' and active and price = 499 and days = 90
                     and kind = 'period' and valid_until is null and title = 'Score Rescue 多益救分計畫') then raise exception 'toeic_90 row'; end if;
    if exists (select 1 from public.products where code in ('toeic_full', 'toeic_180', 'toeic_365') and active) then raise exception 'other toeic active'; end if;
    if not exists (select 1 from public.products where code = 'toeic_full' and kind = 'permanent') then raise exception 'toeic_full kind changed'; end if;
  exception when others then fails := fails || ('L1: ' || sqlerrm); end;

  -- ---------- L2 網站讀得到的商品：未登入與登入都只看得到 toeic_90；備份表不開放 ----------
  n := n + 1;
  begin
    set local role anon;
    select jsonb_agg(code order by code) into j from public.products;
    reset role;
    if j is distinct from '["toeic_90"]'::jsonb then raise exception 'anon sees %', j; end if;
    set local role authenticated;
    select jsonb_agg(code order by code) into j from public.products;
    reset role;
    if j is distinct from '["toeic_90"]'::jsonb then raise exception 'authenticated sees %', j; end if;
    if to_regclass('ops_backup.products_launch_b_20261227') is not null and
       (has_table_privilege('anon', 'ops_backup.products_launch_b_20261227', 'SELECT')
        or has_table_privilege('authenticated', 'ops_backup.products_launch_b_20261227', 'SELECT')
        or has_schema_privilege('anon', 'ops_backup', 'USAGE')
        or has_schema_privilege('authenticated', 'ops_backup', 'USAGE')) then raise exception 'backup table exposed'; end if;
  exception when others then reset role; fails := fails || ('L2: ' || sqlerrm); end;

  -- ---------- L3 新帳號報價：499、新購、期間制 90 天、開通 toeic、品名 ----------
  n := n + 1;
  begin
    select * into q from public.order_quote('lb3@test.local', 'toeic_90', false);
    if not (q.ok and q.kind = 'new' and q.amount = 499 and q.grant_kind = 'period' and q.grant_days = 90
            and q.grant_families = array['toeic'] and q.item = 'Score Rescue 多益救分計畫') then raise exception 'quote %', row_to_json(q); end if;
  exception when others then fails := fails || ('L3: ' || sqlerrm); end;

  -- ---------- L4 其他多益方案都不能買（含永久方案、沒有升級對象） ----------
  n := n + 1;
  begin
    for t in select unnest(array['toeic_full', 'toeic_180', 'toeic_365']) loop
      select * into q from public.order_quote('lb4@test.local', t, false);
      if q.ok or q.reason <> 'no_product' then raise exception '% sellable %', t, row_to_json(q); end if;
    end loop;
    select * into q from public.order_quote('lb4@test.local', 'toeic_90', true);
    if q.ok then raise exception 'upgrade quote ok %', row_to_json(q); end if;
  exception when others then fails := fails || ('L4: ' || sqlerrm); end;

  -- ---------- L5 付款流程：建單快照 → 未付款不開通 → 付款開通 90 天 → 重送通知不重複開通 ----------
  n := n + 1;
  begin
    select * into q from public.order_quote('lb5@test.local', 'toeic_90', false);
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_until, grant_families, item_title)
    values ('LB5A', uid, 'lb5@test.local', 'toeic_90', q.amount, 'pending', 'toeic_90', q.family, q.kind, q.grant_kind, q.grant_days, q.grant_until, q.grant_families, q.item);
    if public.orders_grant_paid('LB5A') <> 'not_paid' then raise exception 'granted while pending'; end if;
    update public.orders set status = 'paid', paid_at = now() where trade_no = 'LB5A';
    t := public.orders_grant_paid('LB5A');
    select ends_at into e1 from public.paid_users where email = 'lb5@test.local';
    if t <> 'granted' or e1 <> now() + 90 * d then raise exception 'grant % %', t, e1 - now(); end if;
    if public.orders_grant_paid('LB5A') <> 'already_granted' then raise exception 'duplicate notify regranted'; end if;
    if (select amount from public.orders where trade_no = 'LB5A') <> 499 then raise exception 'order amount'; end if;
  exception when others then fails := fails || ('L5: ' || sqlerrm); end;

  -- ---------- L6 有效期內續購：報價 renew 499，付款後到期日再加 90 天 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_families)
    values ('LB6A', uid, 'lb6@test.local', 'toeic_90', 499, 'paid', 'toeic_90', 'toeic', 'new', 'period', 90, '{toeic}');
    perform public.orders_grant_paid('LB6A');
    select * into q from public.order_quote('lb6@test.local', 'toeic_90', false);
    if not (q.ok and q.kind = 'renew' and q.amount = 499 and q.grant_days = 90) then raise exception 'renew quote %', row_to_json(q); end if;
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_families, created_at)
    values ('LB6B', uid, 'lb6@test.local', 'toeic_90', 499, 'paid', 'toeic_90', 'toeic', 'renew', 'period', 90, '{toeic}', now() + interval '2 hours');
    t := public.orders_grant_paid('LB6B');
    select ends_at into e1 from public.paid_users where email = 'lb6@test.local';
    if t <> 'granted' or e1 <> now() + 180 * d then raise exception 'renew % %', t, e1 - now(); end if;
  exception when others then fails := fails || ('L6: ' || sqlerrm); end;

  -- ---------- L7 退款：退續購那筆 → 回到第一筆到期日；再退第一筆 → 沒有有效資格 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_families) values
      ('LB7A', uid, 'lb7@test.local', 'toeic_90', 499, 'paid', 'toeic_90', 'toeic', 'new', 'period', 90, '{toeic}');
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_families, created_at) values
      ('LB7B', uid, 'lb7@test.local', 'toeic_90', 499, 'paid', 'toeic_90', 'toeic', 'renew', 'period', 90, '{toeic}', now() + interval '2 hours');
    perform public.orders_grant_paid('LB7A'); perform public.orders_grant_paid('LB7B');
    select * into r from public.orders_mark_refunded('LB7B', true);
    select ends_at into e1 from public.paid_users where email = 'lb7@test.local';
    if not r.revoked or e1 <> now() + 90 * d then raise exception 'after renew refund % %', row_to_json(r), e1 - now(); end if;
    select * into r from public.orders_mark_refunded('LB7A', true);
    if not r.revoked or exists (select 1 from public.paid_users where email = 'lb7@test.local')
       or exists (select 1 from public.entitlements where email = 'lb7@test.local' and revoked_at is null) then raise exception 'after full refund %', row_to_json(r); end if;
  exception when others then fails := fails || ('L7: ' || sqlerrm); end;

  -- ---------- L8 既有永久會員：報價 already；誤付 499 不開通、標記待退款；退那筆後永久資格保留 ----------
  n := n + 1;
  begin
    perform public.ent_add('lb8@test.local', 'toeic', 'toeic_full', 'permanent', null, null, 'legacy:lb8-test', null);
    select * into q from public.order_quote('lb8@test.local', 'toeic_90', false);
    if q.ok or q.reason <> 'already' then raise exception 'member quote %', row_to_json(q); end if;
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_families)
    values ('LB8A', uid, 'lb8@test.local', 'toeic_90', 499, 'paid', 'toeic_90', 'toeic', 'new', 'period', 90, '{toeic}');
    t := public.orders_grant_paid('LB8A');
    if t <> 'already_member' or (select review from public.orders where trade_no = 'LB8A') is distinct from 'duplicate_payment' then raise exception 'mistaken payment %', t; end if;
    select * into r from public.orders_mark_refunded('LB8A', true);
    if r.revoked or not exists (select 1 from public.paid_users where email = 'lb8@test.local' and permanent) then raise exception 'permanent lost %', row_to_json(r); end if;
  exception when others then fails := fails || ('L8: ' || sqlerrm); end;

  -- ---------- L9 停售前建立、停售後才付款的舊永久方案訂單（沒有建單快照）：依購買當時內容開通永久，且連到訂單、退款可撤銷 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code) values ('LB9A', uid, 'lb9@test.local', 'full', 499, 'pending', 'toeic_full');
    update public.orders set status = 'paid', paid_at = now() where trade_no = 'LB9A';
    t := public.orders_grant_paid('LB9A');
    if t <> 'granted' or not exists (select 1 from public.entitlements where order_no = 'LB9A' and kind = 'permanent' and revoked_at is null) then raise exception 'late legacy grant %', t; end if;
    select * into r from public.orders_mark_refunded('LB9A', true);
    if not r.revoked or exists (select 1 from public.paid_users where email = 'lb9@test.local') then raise exception 'late legacy refund %', row_to_json(r); end if;
  exception when others then fails := fails || ('L9: ' || sqlerrm); end;

  -- ---------- L10 人工轉帳開通：toeic_90 開通 90 天、499 元；永久方案被拒；舊習慣 insert into paid_users 被擋 ----------
  n := n + 1;
  begin
    insert into auth.users (id, instance_id, aud, role, email, email_confirmed_at, created_at, updated_at)
    values ('00000000-0000-4000-8000-0000000001b0', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'lb10@test.local', now(), now(), now());
    select * into r from public.ent_grant_manual('lb10@test.local', 'toeic_90', '轉帳測試');
    if r.result <> 'granted' or r.ends_at <> now() + 90 * d then raise exception 'manual %', row_to_json(r); end if;
    if (select amount from public.orders where trade_no = r.trade_no) <> 499 then raise exception 'manual amount'; end if;
    ok := false; begin perform public.ent_grant_manual('lb10@test.local', 'toeic_full', 'x'); exception when others then ok := sqlerrm like '%no_product%'; end;
    if not ok then raise exception 'manual permanent not blocked'; end if;
    ok := false; begin insert into public.paid_users (email, note) values ('lb10x@test.local', 'x'); exception when others then ok := sqlerrm like '%ent_grant_manual%'; end;
    if not ok then raise exception 'view insert not blocked'; end if;
  exception when others then fails := fails || ('L10: ' || sqlerrm); end;

  if array_length(fails, 1) is null then raise exception 'LB_TESTS_PASS: %', n; end if;
  raise exception 'LB_TESTS_FAIL: % of % failed | %', array_length(fails, 1), n, array_to_string(fails, ' | ');
end $$;
