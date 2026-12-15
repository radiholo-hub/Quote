-- orders_mark_refunded 回歸測試（在測試專案的 SQL Editor／MCP 執行）
-- 整段在一個 DO 區塊內執行，最後一定 raise：成功時訊息為「ALL PASS」，交易回復，不留任何資料；
-- 任何一項不符合預期，訊息為「FAIL: …」。
do $$
declare
  uid uuid := (select id from auth.users order by created_at limit 1);
  r record; n int; denied boolean := false;
begin
  if uid is null then raise exception 'FAIL: 測試專案至少需要一個會員帳號（只借用 user_id，不改動它）'; end if;

  -- 測試資料（Email 皆為 example.com）
  insert into public.paid_users(email, note) values
    ('ref-manual@example.com', '人工轉帳 2026-12-01'),        -- A：人工轉帳會員
    ('ref-only@example.com',   'ecpay:SRTESTB1'),             -- B：只靠線上付款
    ('ref-two@example.com',    'ecpay:SRTESTC1'),             -- C：兩筆線上付款（C1 開通、C2 重複）
    ('ref-rev@example.com',    'ecpay:SRTESTD1'),             -- D：兩筆線上付款，先退開通那筆
    ('ref-keep@example.com',   'ecpay:SRTESTE1'),             -- E：不要求撤銷
    ('ref-restore@example.com','restore-test:SRTESTI1');       -- I：手動恢復（非線上付款來源）
  insert into public.orders(trade_no, user_id, email, plan, amount, status, review) values
    ('SRTESTA1', uid, 'ref-manual@example.com', 'full', 499, 'paid', 'duplicate_payment'),
    ('SRTESTB1', uid, 'ref-only@example.com',   'full', 499, 'paid', null),
    ('SRTESTC1', uid, 'ref-two@example.com',    'full', 499, 'paid', null),
    ('SRTESTC2', uid, 'ref-two@example.com',    'full', 499, 'paid', 'duplicate_payment'),
    ('SRTESTD1', uid, 'ref-rev@example.com',    'full', 499, 'paid', null),
    ('SRTESTD2', uid, 'ref-rev@example.com',    'full', 499, 'paid', 'duplicate_payment'),
    ('SRTESTE1', uid, 'ref-keep@example.com',   'full', 499, 'paid', null),
    ('SRTESTF1', uid, 'ref-none@example.com',   'full', 499, 'paid', null),
    ('SRTESTG1', uid, 'ref-none@example.com',   'full', 499, 'pending', null),
    ('SRTESTI1', uid, 'ref-restore@example.com','full', 499, 'paid', null);

  -- A：人工轉帳會員又重複線上付款，退款線上那筆 → 原本的轉帳資格保留
  select * into r from public.orders_mark_refunded('SRTESTA1');
  if r.revoked or r.kept_reason <> 'other_purchase_source' then raise exception 'FAIL A: %', row_to_json(r); end if;
  if not exists (select 1 from public.paid_users where email = 'ref-manual@example.com' and note = '人工轉帳 2026-12-01') then raise exception 'FAIL A: 人工轉帳資格被刪'; end if;

  -- B：只靠線上付款 → 退款即撤銷
  select * into r from public.orders_mark_refunded('SRTESTB1');
  if not r.revoked or r.kept_reason is not null then raise exception 'FAIL B: %', row_to_json(r); end if;
  if exists (select 1 from public.paid_users where email = 'ref-only@example.com') then raise exception 'FAIL B: 未撤銷'; end if;

  -- C：先退重複的 C2 → 保留（C1 仍有效）；再退 C1 → 撤銷
  select * into r from public.orders_mark_refunded('SRTESTC2');
  if r.revoked or r.kept_reason <> 'other_paid_order' then raise exception 'FAIL C2: %', row_to_json(r); end if;
  select * into r from public.orders_mark_refunded('SRTESTC1');
  if not r.revoked then raise exception 'FAIL C1: %', row_to_json(r); end if;

  -- D：先退開通那筆 D1 → 保留（D2 仍有效）；再退 D2 → 資格來源 D1 已退款 → 撤銷
  select * into r from public.orders_mark_refunded('SRTESTD1');
  if r.revoked or r.kept_reason <> 'other_paid_order' then raise exception 'FAIL D1: %', row_to_json(r); end if;
  select * into r from public.orders_mark_refunded('SRTESTD2');
  if not r.revoked then raise exception 'FAIL D2: %', row_to_json(r); end if;

  -- E：p_revoke = false → 只標記退款，不動資格
  select * into r from public.orders_mark_refunded('SRTESTE1', false);
  if r.revoked or r.kept_reason <> 'revoke_not_requested' then raise exception 'FAIL E: %', row_to_json(r); end if;
  if not exists (select 1 from public.paid_users where email = 'ref-keep@example.com') then raise exception 'FAIL E: 資格被刪'; end if;

  -- F：不在付費名單 → 不需撤銷
  select * into r from public.orders_mark_refunded('SRTESTF1');
  if r.revoked or r.kept_reason <> 'not_a_member' then raise exception 'FAIL F: %', row_to_json(r); end if;

  -- G：未付款訂單不能退款；同一筆不能退兩次
  begin perform public.orders_mark_refunded('SRTESTG1'); raise exception 'FAIL G: 未付款訂單被標記退款';
  exception when raise_exception then if sqlerrm like 'FAIL%' then raise; end if; end;
  begin perform public.orders_mark_refunded('SRTESTB1'); raise exception 'FAIL G: 重複退款';
  exception when raise_exception then if sqlerrm like 'FAIL%' then raise; end if; end;

  -- I：資格來源是手動恢復（非線上付款），退款那筆線上訂單 → 保留
  select * into r from public.orders_mark_refunded('SRTESTI1');
  if r.revoked or r.kept_reason <> 'other_purchase_source' then raise exception 'FAIL I: %', row_to_json(r); end if;

  -- H：網頁身分不能執行
  begin
    set local role authenticated;
    perform public.orders_mark_refunded('SRTESTE1');
  exception when insufficient_privilege then denied := true;
  end;
  reset role;
  if not denied then raise exception 'FAIL H: authenticated 可以執行'; end if;

  -- 退款狀態
  select count(*) into n from public.orders where trade_no like 'SRTEST%' and status = 'refunded';
  if n <> 9 then raise exception 'FAIL: 已退款筆數 %，應為 9', n; end if;

  raise exception 'ALL PASS（A 人工轉帳保留、B 撤銷、C/D 兩種順序、E 不撤銷、F 非會員、G 未付款與重複退款被拒、H 網頁身分被拒、I 手動恢復保留）';
end $$;
