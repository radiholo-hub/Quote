-- 多產品／有效期限回歸測試（在測試專案的 SQL Editor 或 execute_sql 執行）。
-- 全部包在一個 DO 區塊裡，最後一定丟出例外 → 整個交易回滾，不留下任何測試資料。
--   全部通過：錯誤訊息為 ENT_TESTS_PASS: <通過項目數>
--   任何一項失敗：錯誤訊息為 ENT_TEST_FAIL <案例>: <說明>
-- 交易內 now() 固定不變，「時間經過」以把 bought_at 往前移再重新排列來模擬。
do $$
declare
  uid uuid := (select id from auth.users order by created_at limit 1);
  passed int := 0;
  r record; t text; e1 timestamptz; e2 timestamptz; q record; ok boolean;
  d interval := interval '1 day';

begin
  -- 測試前先讓期間制商品上架（交易結束會回滾）
  update public.products set active = true where code in ('toeic_90','toeic_365','gsat_trial','gsat_pass_117');
  -- 12/20 setup：本檔的期望值以第一版暫定價（90 天 299、365 天 499）計算；正式定價 C 另見 entitlements_v2.test.sql
  update public.products set price = 299 where code = 'toeic_90';
  update public.products set price = 499 where code = 'toeic_365';


  -- ---------- A：首次購買 90 天 ----------
  select * into q from public.order_quote('a@test.local', 'toeic_90', false);
  if not (q.ok and q.kind = 'new' and q.amount = 299) then raise exception 'ENT_TEST_FAIL A1: quote %', row_to_json(q); end if;
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind)
  values ('TA1', uid, 'a@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
  t := public.orders_grant_paid('TA1');
  select ends_at into e1 from public.paid_users where email = 'a@test.local';
  if t <> 'granted' or e1 <> now() + 90 * d then raise exception 'ENT_TEST_FAIL A2: % %', t, e1; end if;
  passed := passed + 1;

  -- ---------- B：有效期內續購累加（從原到期日往後接） ----------
  select * into q from public.order_quote('a@test.local', 'toeic_90', false);
  if not (q.ok and q.kind = 'renew') then raise exception 'ENT_TEST_FAIL B1: %', row_to_json(q); end if;
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, created_at)
  values ('TA2', uid, 'a@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'renew', now() + interval '2 hours');
  t := public.orders_grant_paid('TA2');
  select max(ends_at) into e1 from public.entitlements where email = 'a@test.local' and revoked_at is null;
  if t <> 'granted' or e1 <> now() + 180 * d then raise exception 'ENT_TEST_FAIL B2: % %', t, e1; end if;
  -- 網站讀的 paid_users.ends_at 是整串的最後一天（12/19 端對端驗收發現原本只顯示目前這一段，已修正）
  select ends_at into e2 from public.paid_users where email = 'a@test.local';
  if e2 <> now() + 180 * d then raise exception 'ENT_TEST_FAIL B3: view ends_at %', e2; end if;
  passed := passed + 1;

  -- ---------- C：續購後升級（升級目前使用中的那一段：90→365，差額 499−299=200，整體到期 +275 天） ----------
  select * into q from public.order_quote('a@test.local', 'toeic_365', true);
  if not (q.ok and q.kind = 'upgrade' and q.amount = 200 and q.base_order = 'TA1') then raise exception 'ENT_TEST_FAIL C1: %', row_to_json(q); end if;
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, base_order)
  values ('TA3', uid, 'a@test.local', 'toeic_365', 200, 'paid', 'toeic_365', 'toeic', 'upgrade', 'TA1');
  t := public.orders_grant_paid('TA3');
  select max(ends_at) into e1 from public.entitlements where email = 'a@test.local' and revoked_at is null;
  if t <> 'granted' or e1 <> now() + 455 * d then raise exception 'ENT_TEST_FAIL C2: % %', t, e1; end if;
  -- 同一段不能再升級一次
  select * into q from public.order_quote('a@test.local', 'toeic_365', true);
  if q.ok or q.reason <> 'no_upgrade_base' then raise exception 'ENT_TEST_FAIL C3: %', row_to_json(q); end if;
  passed := passed + 1;

  -- ---------- D：升級後退款：原單有升級單時不能直接退 → 先退升級單 → 再退原單 ----------
  ok := false;
  begin perform public.orders_mark_refunded('TA1', true); exception when others then ok := sqlerrm like '%refund the upgrade order first%'; end;
  if not ok then raise exception 'ENT_TEST_FAIL D1: base refund was not blocked'; end if;
  select * into r from public.orders_mark_refunded('TA3', true);
  select max(ends_at) into e1 from public.entitlements where email = 'a@test.local' and revoked_at is null;
  if not r.revoked or e1 <> now() + 180 * d then raise exception 'ENT_TEST_FAIL D2: % %', row_to_json(r), e1; end if;
  passed := passed + 1;

  -- ---------- E：多筆訂單部分退款：退第一段，第二段自動往前接；資格仍有效 ----------
  select * into r from public.orders_mark_refunded('TA1', true);
  select min(starts_at), max(ends_at) into e1, e2 from public.entitlements where email = 'a@test.local' and revoked_at is null;
  if not r.revoked or e1 <> now() or e2 <> now() + 90 * d then raise exception 'ENT_TEST_FAIL E1: % %', e1, e2; end if;
  if not exists (select 1 from public.paid_users where email = 'a@test.local') then raise exception 'ENT_TEST_FAIL E2: access lost'; end if;
  passed := passed + 1;

  -- ---------- F：退款但指定保留（p_revoke=false） ----------
  select * into r from public.orders_mark_refunded('TA2', false);
  if r.revoked or r.kept_reason <> 'revoke_not_requested'
     or not exists (select 1 from public.paid_users where email = 'a@test.local') then raise exception 'ENT_TEST_FAIL F1: %', row_to_json(r); end if;
  passed := passed + 1;

  -- ---------- G：到期 → 恢復免費會員；學習紀錄不在這些表，不受影響；之後再買從購買日起算 ----------
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind)
  values ('TG1', uid, 'g@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
  perform public.orders_grant_paid('TG1');
  -- 12/20 setup：模擬「100 天前買、100 天前開始用」＝整段往前移（已開始的段落不再依購買時間重算）
  update public.entitlements set bought_at = bought_at - 100 * d, starts_at = starts_at - 100 * d, ends_at = ends_at - 100 * d where order_no = 'TG1';
  perform public.ent_rechain('g@test.local', 'toeic');
  if exists (select 1 from public.paid_users where email = 'g@test.local') then raise exception 'ENT_TEST_FAIL G1: still active after expiry'; end if;
  select * into q from public.order_quote('g@test.local', 'toeic_90', false);
  if q.kind <> 'new' then raise exception 'ENT_TEST_FAIL G2: %', row_to_json(q); end if;
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind)
  values ('TG2', uid, 'g@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
  perform public.orders_grant_paid('TG2');
  select ends_at into e1 from public.paid_users where email = 'g@test.local';
  if e1 <> now() + 90 * d then raise exception 'ENT_TEST_FAIL G3: %', e1; end if;
  -- 過期的那一段不能拿來升級
  update public.entitlements set bought_at = bought_at - 300 * d, starts_at = starts_at - 300 * d, ends_at = ends_at - 300 * d where order_no = 'TG1';
  update public.entitlements set bought_at = bought_at - 100 * d, starts_at = starts_at - 100 * d, ends_at = ends_at - 100 * d where order_no = 'TG2';
  perform public.ent_rechain('g@test.local', 'toeic');
  select * into q from public.order_quote('g@test.local', 'toeic_365', true);
  if q.ok then raise exception 'ENT_TEST_FAIL G4: expired base upgradable'; end if;
  passed := passed + 1;

  -- ---------- H：重複付款（30 分鐘內同商品兩筆）→ 第二筆照常累加，標記 possible_duplicate；正常續購不標記（見 B） ----------
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, created_at)
  values ('TH1', uid, 'h@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new', now()),
         ('TH2', uid, 'h@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new', now() + interval '3 minutes');
  perform public.orders_grant_paid('TH1');
  t := public.orders_grant_paid('TH2');
  if t <> 'granted_flagged' or (select review from public.orders where trade_no = 'TH2') <> 'possible_duplicate'
     or (select review from public.orders where trade_no = 'TA2') is not null then raise exception 'ENT_TEST_FAIL H1: %', t; end if;
  passed := passed + 1;

  -- ---------- I：既有永久會員權益保留：期間制報價回 already；誤付款不開通、標記待退款 ----------
  -- 12/20 setup：舊習慣 insert into paid_users 只在期間制未上架時可用（上架時會被擋下，見 v2 S4）
  update public.products set active = false where family = 'toeic' and kind = 'period';
  insert into public.paid_users (email, note) values ('Perm@Test.local ', '轉帳 12/18');
  update public.products set active = true where code in ('toeic_90','toeic_365');
  if not exists (select 1 from public.paid_users where email = 'perm@test.local' and permanent) then raise exception 'ENT_TEST_FAIL I1: manual insert'; end if;
  select * into q from public.order_quote('perm@test.local', 'toeic_365', false);
  if q.ok or q.reason <> 'already' then raise exception 'ENT_TEST_FAIL I2: %', row_to_json(q); end if;
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind)
  values ('TI1', uid, 'perm@test.local', 'toeic_365', 499, 'paid', 'toeic_365', 'toeic', 'new');
  t := public.orders_grant_paid('TI1');
  if t <> 'already_member' or (select review from public.orders where trade_no = 'TI1') <> 'duplicate_payment'
     or (select count(*) from public.entitlements where email = 'perm@test.local') <> 1 then raise exception 'ENT_TEST_FAIL I3: %', t; end if;
  -- 舊資料轉入的永久資格仍有效
  if not exists (select 1 from public.entitlements where source like 'legacy:%' and kind = 'permanent' and revoked_at is null) then
    raise exception 'ENT_TEST_FAIL I4: legacy rows missing'; end if;
  passed := passed + 1;

  -- ---------- J：升級單付款前原單被退款 → 不開通、標記 upgrade_invalid ----------
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind)
  values ('TJ1', uid, 'j@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
  perform public.orders_grant_paid('TJ1');
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind, base_order)
  values ('TJ2', uid, 'j@test.local', 'toeic_365', 200, 'pending', 'toeic_365', 'toeic', 'upgrade', 'TJ1');
  perform public.orders_mark_refunded('TJ1', true);
  update public.orders set status = 'paid' where trade_no = 'TJ2';
  t := public.orders_grant_paid('TJ2');
  if t <> 'upgrade_invalid' or exists (select 1 from public.paid_users where email = 'j@test.local') then raise exception 'ENT_TEST_FAIL J1: %', t; end if;
  passed := passed + 1;

  -- ---------- K：產品系列各自獨立：學測通行證不開通多益；權限檢查分系列 ----------
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind)
  values ('TK1', uid, 'k@test.local', 'gsat_pass_117', 399, 'paid', 'gsat_pass_117', 'gsat', 'pass');
  perform public.orders_grant_paid('TK1');
  if exists (select 1 from public.paid_users where email = 'k@test.local')
     or not exists (select 1 from public.entitlements where email = 'k@test.local' and family = 'gsat' and ends_at = '2028-01-31T23:59:59+08:00')
  then raise exception 'ENT_TEST_FAIL K1'; end if;
  select * into q from public.order_quote('k@test.local', 'gsat_pass_117', false);
  if q.reason <> 'already' then raise exception 'ENT_TEST_FAIL K2: %', row_to_json(q); end if;
  passed := passed + 1;

  -- ---------- L：未上架商品不能買；價格由商品表決定 ----------
  update public.products set active = false where code = 'toeic_90';
  select * into q from public.order_quote('l@test.local', 'toeic_90', false);
  if q.ok or q.reason <> 'no_product' then raise exception 'ENT_TEST_FAIL L1'; end if;
  update public.products set active = true, price = 399 where code = 'toeic_90';
  select * into q from public.order_quote('l@test.local', 'toeic_90', false);
  if q.amount <> 399 then raise exception 'ENT_TEST_FAIL L2: %', q.amount; end if;
  passed := passed + 1;

  -- ---------- M：到期提醒：前 7 天、前 1 天；寄過不重寄；永久會員不提醒 ----------
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind)
  values ('TM1', uid, 'm@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
  perform public.orders_grant_paid('TM1');
  if not exists (select 1 from public.ent_due_reminders(now() + 83 * d) x where x.email = 'm@test.local' and x.kind = 'd7') then raise exception 'ENT_TEST_FAIL M1'; end if;
  if not exists (select 1 from public.ent_due_reminders(now() + 89 * d) x where x.email = 'm@test.local' and x.kind = 'd1') then raise exception 'ENT_TEST_FAIL M2'; end if;
  insert into public.ent_reminders (email, family, ends_at, kind)
  select x.email, x.family, x.ends_at, x.kind from public.ent_due_reminders(now() + 83 * d) x where x.email = 'm@test.local';
  if exists (select 1 from public.ent_due_reminders(now() + 83 * d) x where x.email = 'm@test.local') then raise exception 'ENT_TEST_FAIL M3: resent'; end if;
  if exists (select 1 from public.ent_due_reminders(now() + 83 * d) x where x.email = 'perm@test.local') then raise exception 'ENT_TEST_FAIL M4'; end if;
  passed := passed + 1;

  -- ---------- N：學測 30 天體驗：首次啟用起算、每帳號一次、需驗證 Email ----------
  insert into auth.users (id, instance_id, aud, role, email, email_confirmed_at, created_at, updated_at)
  values ('00000000-0000-4000-8000-00000000e001', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'trial@test.local', now(), now(), now()),
         ('00000000-0000-4000-8000-00000000e002', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'unverified@test.local', null, now(), now());
  perform set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-00000000e001","role":"authenticated"}', true);
  select * into r from public.ent_start_trial('gsat');
  if not r.ok or r.ends_at <> now() + 30 * d then raise exception 'ENT_TEST_FAIL N1: %', row_to_json(r); end if;
  select * into r from public.ent_start_trial('gsat');
  if r.ok or r.reason <> 'trial_used' then raise exception 'ENT_TEST_FAIL N2: %', row_to_json(r); end if;
  perform set_config('request.jwt.claims', '{"sub":"00000000-0000-4000-8000-00000000e002","role":"authenticated"}', true);
  select * into r from public.ent_start_trial('gsat');
  if r.ok or r.reason <> 'email_unverified' then raise exception 'ENT_TEST_FAIL N3: %', row_to_json(r); end if;
  passed := passed + 1;

  -- ---------- O：付費內容權限檢查分系列（paid_access_check 第三個參數預設 toeic） ----------
  insert into auth.sessions (id, user_id, created_at, updated_at, aal)
  values ('00000000-0000-4000-8000-0000000005e1', '00000000-0000-4000-8000-00000000e001', now(), now(), 'aal1');
  select * into r from public.paid_access_check('00000000-0000-4000-8000-00000000e001', '00000000-0000-4000-8000-0000000005e1');
  if not r.session_ok or r.paid then raise exception 'ENT_TEST_FAIL O1: %', row_to_json(r); end if;
  select * into r from public.paid_access_check('00000000-0000-4000-8000-00000000e001', '00000000-0000-4000-8000-0000000005e1', 'gsat');
  if not r.paid then raise exception 'ENT_TEST_FAIL O2: %', row_to_json(r); end if;
  passed := passed + 1;

  -- ---------- P：轉帳等人工開通期間制（接在線上訂單之後）；delete from paid_users 只撤銷人工開通，線上訂單保留 ----------
  insert into public.orders (trade_no, user_id, email, plan, amount, status, product_code, family, kind)
  values ('TP1', uid, 'p@test.local', 'toeic_90', 299, 'paid', 'toeic_90', 'toeic', 'new');
  perform public.orders_grant_paid('TP1');
  -- 12/20 setup：人工轉帳改為建立轉帳訂單，需要學員帳號
  insert into auth.users (id, instance_id, aud, role, email, email_confirmed_at, created_at, updated_at)
  values ('00000000-0000-4000-8000-0000000000b1', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'p@test.local', now(), now(), now());
  select * into r from public.ent_grant_manual(' P@test.local', 'toeic_90', '轉帳測試');
  select ends_at into e1 from public.paid_users where email = 'p@test.local';
  if r.ends_at <> now() + 180 * d or e1 <> r.ends_at then raise exception 'ENT_TEST_FAIL P1: % %', r.ends_at, e1; end if;
  delete from public.paid_users where email = 'p@test.local';
  select ends_at into e1 from public.paid_users where email = 'p@test.local';
  if e1 is distinct from now() + 90 * d then raise exception 'ENT_TEST_FAIL P2: %', e1; end if;
  passed := passed + 1;

  raise exception 'ENT_TESTS_PASS: %', passed;
end $$;
