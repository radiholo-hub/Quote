-- 第一輪獨立審查後的回歸測試（2026-12-20）。在測試專案執行；最後一定丟出例外 → 全部回滾，不留資料。
-- 每個案例各自執行並記錄結果（一個失敗不會擋住其他案例），最後一次列出：
--   全部通過：V2_TESTS_PASS: <案例數>
--   有失敗：  V2_TESTS_FAIL: <失敗案例與說明>
-- 「時間經過」的模擬：把整段資格（購買、開始、到期時間）一起往前移，等同「那時候買的、那時候開始用」。
-- R 組只用第一版就有的欄位與函式，可在舊版資料庫上執行，用來證明舊版失敗、新版通過。
do $$
declare
  uid uuid := (select id from auth.users order by created_at limit 1);
  d interval := interval '1 day';
  fails text[] := '{}'; n int := 0;
  r record; q record; t text; e1 timestamptz; e2 timestamptz; ok boolean;

begin
  -- 12/26 setup：本檔期望值以定價 C（90 天 399）與「期間制全部下架時才賣永久方案」計算；
  -- 測試專案 12/26 套用第一階段上架（toeic_90 改 499、toeic_full 下架）後，交易內先還原這兩個前提（結束會回滾）
  update public.products set price = 399 where code = 'toeic_90';
  update public.products set active = true where code = 'toeic_full';
  update public.products set active = true where code in ('toeic_90', 'toeic_365');

  -- ---------- R1 審查重現：60 天前買 A、50 天前續購 B、今天退 A → B 從今天起算 90 天 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind) values
      ('R1A', uid, 'r1@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new'),
      ('R1B', uid, 'r1@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'renew');
    perform public.orders_grant_paid('R1A'); perform public.orders_grant_paid('R1B');
    update public.entitlements set bought_at = bought_at - 60 * d, starts_at = starts_at - 60 * d, ends_at = ends_at - 60 * d
     where order_no in ('R1A', 'R1B');
    update public.entitlements set bought_at = now() - 50 * d where order_no = 'R1B';
    select ends_at into e1 from public.paid_users where email = 'r1@test.local';
    if e1 <> now() + 120 * d then raise exception 'setup: before refund % days', extract(day from e1 - now()); end if;
    perform public.orders_mark_refunded('R1A', true);
    select starts_at, ends_at into e1, e2 from public.entitlements where order_no = 'R1B';
    if e1 <> now() or e2 <> now() + 90 * d then
      raise exception 'B starts % ends % (expected today, +90)', e1 - now(), e2 - now(); end if;
  exception when others then fails := fails || ('R1: ' || sqlerrm); end;

  -- ---------- R2 退尚未開始的續購：使用中的 A 不受影響 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind) values
      ('R2A', uid, 'r2@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new'),
      ('R2B', uid, 'r2@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'renew');
    perform public.orders_grant_paid('R2A'); perform public.orders_grant_paid('R2B');
    update public.entitlements set bought_at = bought_at - 60 * d, starts_at = starts_at - 60 * d, ends_at = ends_at - 60 * d
     where order_no in ('R2A', 'R2B');
    perform public.orders_mark_refunded('R2B', true);
    select ends_at into e1 from public.paid_users where email = 'r2@test.local';
    if e1 <> now() + 30 * d then raise exception 'A ends % (expected +30)', e1 - now(); end if;
  exception when others then fails := fails || ('R2: ' || sqlerrm); end;

  -- ---------- R3 已用完的 A 退款：已開始使用的 B 不得被重算（不縮短、不重複取得） ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind) values
      ('R3A', uid, 'r3@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new'),
      ('R3B', uid, 'r3@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'renew');
    perform public.orders_grant_paid('R3A'); perform public.orders_grant_paid('R3B');
    update public.entitlements set bought_at = bought_at - 100 * d, starts_at = starts_at - 100 * d, ends_at = ends_at - 100 * d
     where order_no in ('R3A', 'R3B');
    update public.entitlements set bought_at = now() - 50 * d where order_no = 'R3B';
    perform public.orders_mark_refunded('R3A', true);
    select starts_at, ends_at into e1, e2 from public.entitlements where order_no = 'R3B';
    if e1 <> now() - 10 * d or e2 <> now() + 80 * d then
      raise exception 'B moved to % .. % (expected -10 .. +80)', e1 - now(), e2 - now(); end if;
  exception when others then fails := fails || ('R3: ' || sqlerrm); end;

  -- ---------- R4 多筆退款：退中間 B → C 往前接；再退使用中的 A → C 從今天起算 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, created_at) values
      ('R4A', uid, 'r4@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new', now() - 60 * d),
      ('R4B', uid, 'r4@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'renew', now() - 50 * d),
      ('R4C', uid, 'r4@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'renew', now() - 40 * d);
    perform public.orders_grant_paid('R4A'); perform public.orders_grant_paid('R4B'); perform public.orders_grant_paid('R4C');
    update public.entitlements set bought_at = bought_at - 60 * d, starts_at = starts_at - 60 * d, ends_at = ends_at - 60 * d
     where order_no in ('R4A', 'R4B', 'R4C');
    perform public.orders_mark_refunded('R4B', true);
    select starts_at, ends_at into e1, e2 from public.entitlements where order_no = 'R4C';
    if e1 <> now() + 30 * d or e2 <> now() + 120 * d then raise exception 'after B refund C % .. %', e1 - now(), e2 - now(); end if;
    perform public.orders_mark_refunded('R4A', true);
    select starts_at, ends_at into e1, e2 from public.entitlements where order_no = 'R4C';
    if e1 <> now() or e2 <> now() + 90 * d then raise exception 'after A refund C % .. %', e1 - now(), e2 - now(); end if;
  exception when others then fails := fails || ('R4: ' || sqlerrm); end;

  -- ---------- R5 續購後升級（跨日期）：升級段排在最後；退升級 → 回到原到期日；已開始的升級段退款只結束剩餘部分 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind) values
      ('R5A', uid, 'r5@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
    perform public.orders_grant_paid('R5A');
    update public.entitlements set bought_at = bought_at - 60 * d, starts_at = starts_at - 60 * d, ends_at = ends_at - 60 * d where order_no = 'R5A';
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, base_order) values
      ('R5U', uid, 'r5@test.local', 'toeic_365', 200, 'paid', 'toeic_365', 'toeic', 'upgrade', 'R5A');
    t := public.orders_grant_paid('R5U');
    select ends_at into e1 from public.paid_users where email = 'r5@test.local';
    if t <> 'granted' or e1 <> now() + 305 * d then raise exception 'after upgrade % %', t, e1 - now(); end if;
    -- 升級段尚未開始 → 退升級單：回到 A 的到期日
    perform public.orders_mark_refunded('R5U', true);
    select ends_at into e1 from public.paid_users where email = 'r5@test.local';
    if e1 <> now() + 30 * d then raise exception 'after upgrade refund %', e1 - now(); end if;
    -- 已開始使用的升級段：A 已用完、升級段用了 10 天 → 退升級單：今天結束，不退回 A、不重複取得
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind) values
      ('R5C', uid, 'r5b@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
    perform public.orders_grant_paid('R5C');
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, base_order) values
      ('R5V', uid, 'r5b@test.local', 'toeic_365', 200, 'paid', 'toeic_365', 'toeic', 'upgrade', 'R5C');
    perform public.orders_grant_paid('R5V');
    update public.entitlements set bought_at = bought_at - 100 * d, starts_at = starts_at - 100 * d, ends_at = ends_at - 100 * d
     where order_no in ('R5C', 'R5V');
    perform public.orders_mark_refunded('R5V', true);
    if exists (select 1 from public.paid_users where email = 'r5b@test.local') then raise exception 'used upgrade refund left access'; end if;
    select starts_at, ends_at into e1, e2 from public.entitlements where order_no = 'R5C';
    if e1 <> now() - 100 * d or e2 <> now() - 10 * d then raise exception 'used base moved % .. %', e1 - now(), e2 - now(); end if;
  exception when others then fails := fails || ('R5: ' || sqlerrm); end;

  -- ---------- R6 到期後隔一段時間再買：新段從購買日起算；退掉早已用完的舊段，新段不動 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, created_at) values
      ('R6A', uid, 'r6@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new', now() - 200 * d);
    perform public.orders_grant_paid('R6A');
    update public.entitlements set bought_at = bought_at - 200 * d, starts_at = starts_at - 200 * d, ends_at = ends_at - 200 * d where order_no = 'R6A';
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind) values
      ('R6B', uid, 'r6@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
    perform public.orders_grant_paid('R6B');
    perform public.orders_mark_refunded('R6A', true);
    select starts_at, ends_at into e1, e2 from public.entitlements where order_no = 'R6B';
    if e1 <> now() or e2 <> now() + 90 * d then raise exception 'B % .. %', e1 - now(), e2 - now(); end if;
  exception when others then fails := fails || ('R6: ' || sqlerrm); end;

  -- ---------- S1 建單固定商品內容：建單後改了天數與價格，付款開通仍依建單當時 ----------
  n := n + 1;
  begin
    update public.products set active = true where code in ('toeic_90', 'toeic_180');
    select * into q from public.order_quote('s1@test.local', 'toeic_90', false);
    if q.amount <> 399 or q.grant_days <> 90 or q.grant_kind <> 'period' then raise exception 'quote %', row_to_json(q); end if;
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_families, item_title)
    values ('S1A', uid, 's1@test.local', 'toeic_90', q.amount, 'pending', 'toeic_90', q.family, q.kind, q.grant_kind, q.grant_days, q.grant_families, q.item);
    update public.products set days = 120, price = 999 where code = 'toeic_90';
    update public.orders set status = 'paid' where trade_no = 'S1A';
    perform public.orders_grant_paid('S1A');
    select ends_at into e1 from public.paid_users where email = 's1@test.local';
    if e1 <> now() + 90 * d then raise exception 'granted %', e1 - now(); end if;
    update public.products set days = 90, price = 399 where code = 'toeic_90';
  exception when others then fails := fails || ('S1: ' || sqlerrm); end;

  -- ---------- S2 toeic_180 獨立商品；90→180 升級補 300（原價購買），加 90 天；toeic_365 不被改動 ----------
  n := n + 1;
  begin
    select * into q from public.order_quote('s2@test.local', 'toeic_180', false);
    if not q.ok or q.amount <> 699 or q.grant_days <> 180 then raise exception '180 quote %', row_to_json(q); end if;
    if not exists (select 1 from public.product_grants where product_code = 'toeic_180' and family = 'toeic') then raise exception 'no grants row'; end if;
    if (select days from public.products where code = 'toeic_365') <> 365 then raise exception 'toeic_365 changed'; end if;
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, grant_kind, grant_days, grant_families)
    values ('S2A', uid, 's2@test.local', 'toeic_90', 399, 'paid', 'toeic_90', 'toeic', 'new', 'period', 90, '{toeic}');
    perform public.orders_grant_paid('S2A');
    select * into q from public.order_quote('s2@test.local', 'toeic_180', true);
    if not q.ok or q.amount <> 300 or q.grant_days <> 90 or q.base_order <> 'S2A' then raise exception 'upgrade quote %', row_to_json(q); end if;
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, base_order, grant_kind, grant_days, grant_families)
    values ('S2U', uid, 's2@test.local', 'toeic_180', 300, 'pending', 'toeic_180', 'toeic', 'upgrade', 'S2A', 'period', 90, '{toeic}');
    update public.products set days = 200 where code = 'toeic_180';     -- 付款前改商品
    update public.orders set status = 'paid' where trade_no = 'S2U';
    perform public.orders_grant_paid('S2U');
    select ends_at into e1 from public.paid_users where email = 's2@test.local';
    if e1 <> now() + 180 * d then raise exception 'after upgrade %', e1 - now(); end if;
    update public.products set days = 180 where code = 'toeic_180';
    -- 續購 180：接在後面
    select * into q from public.order_quote('s2@test.local', 'toeic_180', false);
    if q.kind <> 'renew' or q.amount <> 699 then raise exception 'renew quote %', row_to_json(q); end if;
  exception when others then fails := fails || ('S2: ' || sqlerrm); end;

  -- ---------- S3 期間制上架時停售永久方案；全部期間制下架時才可賣 ----------
  n := n + 1;
  begin
    select * into q from public.order_quote('s3@test.local', 'toeic_full', false);
    if q.ok or q.reason <> 'no_product' then raise exception 'permanent sellable while period on sale: %', row_to_json(q); end if;
    update public.products set active = false where family = 'toeic' and kind = 'period';
    select * into q from public.order_quote('s3@test.local', 'toeic_full', false);
    if not q.ok or q.amount <> 499 or q.grant_kind <> 'permanent' then raise exception 'legacy quote %', row_to_json(q); end if;
    update public.products set active = true where code in ('toeic_90', 'toeic_180', 'toeic_365');
  exception when others then fails := fails || ('S3: ' || sqlerrm); end;

  -- ---------- S4 人工轉帳走同一套規則：建立轉帳訂單、接續、30 分鐘內重複標記、升級、退款 ----------
  n := n + 1;
  begin
    insert into auth.users (id, instance_id, aud, role, email, email_confirmed_at, created_at, updated_at)
    values ('00000000-0000-4000-8000-0000000000a4', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 's4@test.local', now(), now(), now());
    select * into r from public.ent_grant_manual('S4@Test.local ', 'toeic_90', '轉帳 末五碼 11111');
    if r.result <> 'granted' or r.ends_at <> now() + 90 * d or r.trade_no !~ '^MT' then raise exception 'manual 1 %', row_to_json(r); end if;
    if (select payment_type from public.orders where trade_no = r.trade_no) <> 'manual_transfer' then raise exception 'payment_type'; end if;
    select * into r from public.ent_grant_manual('s4@test.local', 'toeic_90', '轉帳 末五碼 22222');
    if r.result <> 'granted_flagged' or r.ends_at <> now() + 180 * d then raise exception 'manual 2 %', row_to_json(r); end if;
    select * into r from public.ent_grant_manual('s4@test.local', 'toeic_180', '轉帳 升級', true);
    if r.result <> 'granted' or r.ends_at <> now() + 270 * d then raise exception 'manual upgrade %', row_to_json(r); end if;
    -- 期間制上架時：人工也不能開永久、舊習慣 insert into paid_users 會被擋下並提示改用 ent_grant_manual
    ok := false; begin perform public.ent_grant_manual('s4@test.local', 'toeic_full', 'x'); exception when others then ok := sqlerrm like '%no_product%'; end;
    if not ok then raise exception 'manual permanent not blocked'; end if;
    ok := false; begin insert into public.paid_users (email, note) values ('s4x@test.local', 'x'); exception when others then ok := sqlerrm like '%ent_grant_manual%'; end;
    if not ok then raise exception 'view insert not blocked'; end if;
    -- 沒有帳號的 Email
    ok := false; begin perform public.ent_grant_manual('nobody@test.local', 'toeic_90', 'x'); exception when others then ok := sqlerrm like '%no account%'; end;
    if not ok then raise exception 'missing account not blocked'; end if;
  exception when others then fails := fails || ('S4: ' || sqlerrm); end;

  -- ---------- S5 舊訂單（沒有建單快照）仍依商品開通 ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status) values ('S5A', uid, 's5@test.local', 'full', 499, 'paid');
    t := public.orders_grant_paid('S5A');
    if t <> 'granted' or not exists (select 1 from public.paid_users where email = 's5@test.local' and permanent) then raise exception 'legacy order %', t; end if;
  exception when others then fails := fails || ('S5: ' || sqlerrm); end;

  -- ---------- S6 到期提醒寄送前先登記（避免寄出後記錄失敗而重寄） ----------
  n := n + 1;
  begin
    insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind) values
      ('S6A', uid, 's6@test.local', 'toeic_90', 399, 'paid', 'toeic_90', 'toeic', 'new');
    perform public.orders_grant_paid('S6A');
    select * into r from public.ent_due_reminders(now() + 83 * d) x where x.email = 's6@test.local';
    if r.kind <> 'd7' then raise exception 'not due'; end if;
    insert into public.ent_reminders (email, family, ends_at, kind, status) values (r.email, r.family, r.ends_at, r.kind, 'sending');
    if exists (select 1 from public.ent_due_reminders(now() + 83 * d) x where x.email = 's6@test.local') then raise exception 'claimed reminder listed again'; end if;
  exception when others then fails := fails || ('S6: ' || sqlerrm); end;

  if array_length(fails, 1) is null then raise exception 'V2_TESTS_PASS: %', n; end if;
  raise exception 'V2_TESTS_FAIL: % of % failed | %', array_length(fails, 1), n, array_to_string(fails, ' | ');
end $$;
