-- score-rescue/PAID_SETUP.md（90 天方案：人工開通、退款、每日對帳）每段 SQL 的實際執行測試（2026-12-26 指令 7）。
-- 在測試專案執行（需已套用 20261218000000_entitlements 與 20261226053453_launch_b_90d）；建立可識別的測試帳號（@ops.test.local），
-- 最後一定丟出例外 → 全部回滾，不留資料。全部通過：OPS_TESTS_PASS: <案例數>；有失敗：OPS_TESTS_FAIL: <說明>
do $$
declare
  d interval := interval '1 day';
  fails text[] := '{}'; n int := 0; r record; ok boolean; c int; t1 text; t2 text;
begin
  insert into auth.users (id, instance_id, aud, role, email, email_confirmed_at, created_at, updated_at) values
    ('00000000-0000-4000-8000-00000000f001', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'h1@ops.test.local', now(), now(), now()),
    ('00000000-0000-4000-8000-00000000f002', '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated', 'h2@ops.test.local', now(), now(), now());
  insert into public.entitlements (email, family, product_code, kind, ends_at, source)
  values ('h2@ops.test.local', 'toeic', 'toeic_full', 'permanent', null, 'manual:legacy-test');

  -- O1 賣出一個時：ent_grant_manual 開通 90 天，建立 MT 開頭的轉帳訂單
  n := n + 1;
  begin
    select * into r from public.ent_grant_manual('H1@ops.test.local ', 'toeic_90', '轉帳 測試 末五碼 00000');
    if r.result <> 'granted' or r.ends_at <> now() + 90 * d or r.trade_no !~ '^MT' then raise exception 'grant %', row_to_json(r); end if;
    t1 := r.trade_no;
    if (select payment_type || '/' || amount from public.orders where trade_no = t1) <> 'manual_transfer/499' then raise exception 'order fields'; end if;
  exception when others then fails := fails || ('O1: ' || sqlerrm); end;

  -- O2 30 分鐘內再開一次：granted_flagged，接在原到期日之後，訂單標記 possible_duplicate
  n := n + 1;
  begin
    select * into r from public.ent_grant_manual('h1@ops.test.local', 'toeic_90', '轉帳 測試 末五碼 00001');
    if r.result <> 'granted_flagged' or r.ends_at <> now() + 180 * d then raise exception 'flag %', row_to_json(r); end if;
    t2 := r.trade_no;
    if (select review from public.orders where trade_no = t2) is distinct from 'possible_duplicate' then raise exception 'review'; end if;
  exception when others then fails := fails || ('O2: ' || sqlerrm); end;

  -- O3 查一位會員目前的資格（手冊查詢）
  n := n + 1;
  begin
    select count(*) into c from (select product_code, kind, starts_at, ends_at, source, order_no, revoked_at, revoke_reason
      from public.entitlements where email = lower('H1@ops.test.local') order by starts_at) x;
    if c <> 2 then raise exception 'ent rows %', c; end if;
  exception when others then fails := fails || ('O3: ' || sqlerrm); end;

  -- O4 每日對帳 1～4（手冊查詢；只看測試帳號的訂單）
  n := n + 1;
  begin
    select count(*) into c from (select trade_no, amount, payment_type, paid_at, review from public.orders
      where status = 'paid' and granted_at is null order by paid_at) x where x.trade_no in (t1, t2);
    if c <> 0 then raise exception 'paid not granted %', c; end if;
    select count(*) into c from (select trade_no, amount, payment_type, review, paid_at from public.orders
      where review is not null and status = 'paid' order by paid_at) x where x.trade_no in (t1, t2);
    if c <> 1 then raise exception 'review list %', c; end if;
    select count(*) into c from (select trade_no, amount, rtn_code, created_at from public.orders where status = 'amount_mismatch') x
     where x.trade_no in (t1, t2);
    if c <> 0 then raise exception 'mismatch %', c; end if;
    select count(*) into c from (select trade_no, amount, payment_type, paid_at at time zone 'Asia/Taipei' as paid_tw, status
      from public.orders
     where status in ('paid', 'refunded') and paid_at is not null and coalesce(simulate_paid, false) = false
       and (paid_at at time zone 'Asia/Taipei')::date = (now() at time zone 'Asia/Taipei')::date - 1
     order by paid_at) x where x.trade_no in (t1, t2);
    if c <> 0 then raise exception 'yesterday list should not include today %', c; end if;
  exception when others then fails := fails || ('O4: ' || sqlerrm); end;

  -- O5 退款：orders_mark_refunded 撤銷那一段，後面的期間往前接續
  n := n + 1;
  begin
    select * into r from public.orders_mark_refunded(t2);
    if not r.revoked then raise exception 'not revoked %', row_to_json(r); end if;
    if (select max(ends_at) from public.entitlements where email = 'h1@ops.test.local' and revoked_at is null) <> now() + 90 * d then
      raise exception 'ends after refund'; end if;
    if (select status from public.orders where trade_no = t2) <> 'refunded' then raise exception 'status'; end if;
  exception when others then fails := fails || ('O5: ' || sqlerrm); end;

  -- O6 錯誤訊息：沒登入過的 Email、永久方案代碼、永久會員再買
  n := n + 1;
  begin
    ok := false; begin perform public.ent_grant_manual('nobody@ops.test.local', 'toeic_90', 'x'); exception when others then ok := sqlerrm like 'no account for%'; end;
    if not ok then raise exception 'no account'; end if;
    ok := false; begin perform public.ent_grant_manual('h1@ops.test.local', 'toeic_full', 'x'); exception when others then ok := sqlerrm like '%no_product%'; end;
    if not ok then raise exception 'no_product'; end if;
    ok := false; begin perform public.ent_grant_manual('h2@ops.test.local', 'toeic_90', 'x'); exception when others then ok := sqlerrm like '%already%'; end;
    if not ok then raise exception 'already'; end if;
  exception when others then fails := fails || ('O6: ' || sqlerrm); end;

  -- O7 不要再新增 paid_users：期間制上架時被擋下並提示 ent_grant_manual
  n := n + 1;
  begin
    ok := false; begin insert into public.paid_users (email, note) values ('h3@ops.test.local', 'x'); exception when others then ok := sqlerrm like '%ent_grant_manual%'; end;
    if not ok then raise exception 'insert not blocked'; end if;
  exception when others then fails := fails || ('O7: ' || sqlerrm); end;

  -- O8 舊永久會員退款：delete from paid_users 撤銷人工開通的資格
  n := n + 1;
  begin
    delete from public.paid_users where email = lower('H2@ops.test.local');
    if exists (select 1 from public.entitlements where email = 'h2@ops.test.local' and revoked_at is null) then raise exception 'not revoked'; end if;
    if exists (select 1 from public.paid_users where email = 'h2@ops.test.local') then raise exception 'still paid'; end if;
  exception when others then fails := fails || ('O8: ' || sqlerrm); end;

  if array_length(fails, 1) is null then raise exception 'OPS_TESTS_PASS: %', n; end if;
  raise exception 'OPS_TESTS_FAIL: % of % failed | %', array_length(fails, 1), n, array_to_string(fails, ' | ');
end $$;
