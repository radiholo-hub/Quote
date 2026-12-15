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

  -- J（12/15 外部審查重現）：A 退款但指定保留（p_revoke=false）→ 之後重複付款 B → 退款 B（p_revoke=true）→ 指定保留的資格不得被刪
  insert into public.paid_users(email, note) values ('ref-keep2@example.com', 'ecpay:SRTESTJ1');
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTJ1', uid, 'ref-keep2@example.com', 'full', 499, 'paid');
  select * into r from public.orders_mark_refunded('SRTESTJ1', false);
  if r.revoked or r.kept_reason <> 'revoke_not_requested' then raise exception 'FAIL J1: %', row_to_json(r); end if;
  if not exists (select 1 from public.paid_users where email = 'ref-keep2@example.com' and note like 'retained-after-refund:SRTESTJ1%') then
    raise exception 'FAIL J1: 指定保留沒有被記錄'; end if;
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTJ2', uid, 'ref-keep2@example.com', 'full', 499, 'paid');
  if public.orders_grant_paid('SRTESTJ2') <> 'already_member' then raise exception 'FAIL J2: 重複付款應判定為已是會員'; end if;
  if (select review from public.orders where trade_no = 'SRTESTJ2') is distinct from 'duplicate_payment' then raise exception 'FAIL J2: 未標記待退款'; end if;
  select * into r from public.orders_mark_refunded('SRTESTJ2', true);
  if r.revoked or r.kept_reason <> 'other_purchase_source' then raise exception 'FAIL J: 指定保留的資格被刪 %', row_to_json(r); end if;
  if not exists (select 1 from public.paid_users where email = 'ref-keep2@example.com') then raise exception 'FAIL J: 資格不見'; end if;

  -- J3：保留鏈——A 退款（要撤銷，但 B 仍有效 → 保留）→ B 退款指定保留 → C 重複付款後退款 → 仍保留
  insert into public.paid_users(email, note) values ('ref-chain@example.com', 'ecpay:SRTESTL1');
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values
    ('SRTESTL1', uid, 'ref-chain@example.com', 'full', 499, 'paid'), ('SRTESTL2', uid, 'ref-chain@example.com', 'full', 499, 'paid');
  select * into r from public.orders_mark_refunded('SRTESTL1', true);
  if r.revoked or r.kept_reason <> 'other_paid_order' then raise exception 'FAIL J3a: %', row_to_json(r); end if;
  select * into r from public.orders_mark_refunded('SRTESTL2', false);
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTL3', uid, 'ref-chain@example.com', 'full', 499, 'paid');
  perform public.orders_grant_paid('SRTESTL3');
  select * into r from public.orders_mark_refunded('SRTESTL3', true);
  if r.revoked or not exists (select 1 from public.paid_users where email = 'ref-chain@example.com') then raise exception 'FAIL J3: %', row_to_json(r); end if;

  -- M（第三輪審查重現）：A 付款開通 → B 重複付款 → 先退 B 並指定保留 → 再退 A 要求撤銷 → 指定保留的資格不得消失
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTM1', uid, 'ref-keepb@example.com', 'full', 499, 'paid');
  if public.orders_grant_paid('SRTESTM1') <> 'granted' then raise exception 'FAIL M: A 未開通'; end if;
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTM2', uid, 'ref-keepb@example.com', 'full', 499, 'paid');
  if public.orders_grant_paid('SRTESTM2') <> 'already_member' then raise exception 'FAIL M: B 應為重複付款'; end if;
  select * into r from public.orders_mark_refunded('SRTESTM2', false);
  if r.revoked or r.kept_reason <> 'revoke_not_requested' then raise exception 'FAIL M1: %', row_to_json(r); end if;
  if not exists (select 1 from public.paid_users where email = 'ref-keepb@example.com' and note like 'retained-after-refund:SRTESTM2 (ecpay:SRTESTM1)') then
    raise exception 'FAIL M1: 指定保留沒有被記錄（來源訂單 A 尚未退款時）'; end if;
  select * into r from public.orders_mark_refunded('SRTESTM1', true);
  if r.revoked or r.kept_reason <> 'other_purchase_source' then raise exception 'FAIL M: 指定保留的資格被刪 %', row_to_json(r); end if;
  if not exists (select 1 from public.paid_users where email = 'ref-keepb@example.com') then raise exception 'FAIL M: 資格不見'; end if;
  -- M2：指定保留之後再有新付款、再退款（要求撤銷）→ 仍保留，且不改動保留紀錄
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTM3', uid, 'ref-keepb@example.com', 'full', 499, 'paid');
  if public.orders_grant_paid('SRTESTM3') <> 'already_member' then raise exception 'FAIL M2: 新付款'; end if;
  select * into r from public.orders_mark_refunded('SRTESTM3', true);
  if r.revoked or (select note from public.paid_users where email = 'ref-keepb@example.com') not like 'retained-after-refund:SRTESTM2%' then
    raise exception 'FAIL M2: %', row_to_json(r); end if;
  -- M3：人工轉帳會員退款時指定保留 → 人工來源不被改寫
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTM4', uid, 'ref-manual@example.com', 'full', 499, 'paid');
  select * into r from public.orders_mark_refunded('SRTESTM4', false);
  if (select note from public.paid_users where email = 'ref-manual@example.com') <> '人工轉帳 2026-12-01' then raise exception 'FAIL M3: 人工來源被改寫'; end if;

  -- K：退款後，綠界重送付款通知（開通函式）不得恢復已撤銷資格，也不得開通已退款訂單
  if public.orders_grant_paid('SRTESTB1') <> 'not_paid' then raise exception 'FAIL K1: 已退款訂單被開通'; end if;
  if exists (select 1 from public.paid_users where email = 'ref-only@example.com') then raise exception 'FAIL K1: 已撤銷資格被恢復'; end if;
  if public.orders_grant_paid('SRTESTJ1') <> 'not_paid' then raise exception 'FAIL K2: 已退款訂單被開通'; end if;
  -- K3：一般付款開通與重複開通
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTK3', uid, 'ref-new@example.com', 'full', 499, 'paid');
  if public.orders_grant_paid('SRTESTK3') <> 'granted' then raise exception 'FAIL K3: 未開通'; end if;
  if (select note from public.paid_users where email = 'ref-new@example.com') <> 'ecpay:SRTESTK3' then raise exception 'FAIL K3: 來源不符'; end if;
  if public.orders_grant_paid('SRTESTK3') <> 'already_granted' then raise exception 'FAIL K3: 重複開通'; end if;
  -- K4：人工轉帳會員付款 → 不覆寫人工來源、標記待退款
  insert into public.orders(trade_no, user_id, email, plan, amount, status) values ('SRTESTK4', uid, 'ref-manual@example.com', 'full', 499, 'paid');
  if public.orders_grant_paid('SRTESTK4') <> 'already_member' then raise exception 'FAIL K4'; end if;
  if (select note from public.paid_users where email = 'ref-manual@example.com') <> '人工轉帳 2026-12-01' then raise exception 'FAIL K4: 人工來源被覆寫'; end if;
  if (select review from public.orders where trade_no = 'SRTESTK4') is distinct from 'duplicate_payment' then raise exception 'FAIL K4: 未標記待退款'; end if;
  -- K5：網頁身分不能呼叫開通函式
  denied := false;
  begin set local role authenticated; perform public.orders_grant_paid('SRTESTK3');
  exception when insufficient_privilege then denied := true; end;
  reset role;
  if not denied then raise exception 'FAIL K5: authenticated 可以呼叫開通函式'; end if;
  denied := false;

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
  if n <> 18 then raise exception 'FAIL: 已退款筆數 %，應為 18', n; end if;

  raise exception 'ALL PASS（A 人工轉帳保留、B 撤銷、C/D 兩種順序、E 不撤銷、F 非會員、G 未付款與重複退款被拒、H 網頁身分被拒、I 手動恢復保留、J 指定保留後重複付款退款仍保留、J3 保留鏈、K 退款後重送不恢復與開通函式、M 來源訂單未退款時指定保留仍有效）';
end $$;
