-- 轉換統計第二段（付款與開通，supabase/queries/score_rescue_funnel.sql）回歸測試（2026-12-26 補強 B4）。
-- 在測試專案執行；建立可識別的測試訂單（Email 結尾 @funnel.test.local），比對統計值的增加量；最後一定丟出例外 → 全部回滾。
--   通過：FUNNEL_SPLIT_PASS: <項目數>；失敗：FUNNEL_SPLIT_FAIL: <差異>
-- 下面的查詢字串由 score_rescue_funnel.sql 第二段複製（去掉註解）；修改該檔第二段時要一併更新。
do $$
declare
  uid uuid := (select id from auth.users order by created_at limit 1);
  q text := 'with params as ( select (now() - interval ''30 days'') as since, now() as until ), o as ( select o.*, (o.payment_type = ''manual_transfer'')                     as manual, (o.status in (''paid'', ''refunded'') and o.paid_at is not null) as confirmed from public.orders o where coalesce(o.simulate_paid, false) = false ), pay as ( select count(*) filter (where confirmed and not manual and paid_at >= p.since and paid_at < p.until)               as online_paid_orders, count(*) filter (where confirmed and manual     and paid_at >= p.since and paid_at < p.until)               as manual_confirmed_orders, count(*) filter (where confirmed                and paid_at >= p.since and paid_at < p.until)               as all_confirmed_orders, coalesce(sum(amount) filter (where confirmed and paid_at >= p.since and paid_at < p.until), 0)              as confirmed_amount, count(*) filter (where status = ''refunded'' and refunded_at >= p.since and refunded_at < p.until)            as refunded_orders, coalesce(sum(amount) filter (where status = ''refunded'' and refunded_at >= p.since and refunded_at < p.until), 0) as refunded_amount, count(distinct email) filter (where confirmed and paid_at >= p.since and paid_at < p.until)                 as paying_members from o, params p ), gr as ( select count(*)                as granted_orders, count(distinct o.email) as granted_members from o, params p where o.granted_at >= p.since and o.granted_at < p.until and exists (select 1 from public.entitlements e where e.order_no = o.trade_no) ) select ''線上付款成功（訂單數）''           as "項目", online_paid_orders::bigint      as "數值" from pay union all select ''人工轉帳確認成功（訂單數）'',      manual_confirmed_orders        from pay union all select ''全部確認付款（訂單數）'',          all_confirmed_orders           from pay union all select ''確認付款（不重複會員數）'',        paying_members                 from pay union all select ''成功開通（訂單數）'',              granted_orders                 from gr union all select ''成功開通（不重複會員數）'',        granted_members                from gr union all select ''已退款（訂單數）'',                refunded_orders                from pay union all select ''確認收款金額（元）'',              confirmed_amount               from pay union all select ''退款金額（元）'',                  refunded_amount                from pay union all select ''實際淨收款（元）'',                confirmed_amount - refunded_amount from pay';
  exp jsonb := '{"線上付款成功（訂單數）":2,"人工轉帳確認成功（訂單數）":2,"全部確認付款（訂單數）":4,"確認付款（不重複會員數）":3,
                 "成功開通（訂單數）":3,"成功開通（不重複會員數）":2,"已退款（訂單數）":1,
                 "確認收款金額（元）":1996,"退款金額（元）":499,"實際淨收款（元）":1497}';
  b jsonb; a jsonb; k text; fails text[] := '{}';
begin
  if uid is null then raise exception 'FUNNEL_SPLIT_FAIL: no auth user in test project'; end if;
  execute 'select jsonb_object_agg("項目","數值") from (' || q || ') x' into b;
  insert into public.orders (trade_no, user_id, email, amount, status, payment_type, simulate_paid, paid_at, granted_at, refunded_at, product_code, family) values
    ('FTEST1', uid, 'fa@funnel.test.local', 499, 'paid',     'Credit_CreditCard', false, now() - interval '2 days', now() - interval '2 days', null, 'toeic_90', 'toeic'),
    ('FTEST2', uid, 'fb@funnel.test.local', 499, 'refunded', 'Credit_CreditCard', false, now() - interval '2 days', null, now() - interval '1 day', 'toeic_90', 'toeic'),
    ('FTEST3', uid, 'fc@funnel.test.local', 499, 'paid',     'manual_transfer',   null,  now() - interval '1 day',  now() - interval '1 day',  null, 'toeic_90', 'toeic'),
    ('FTEST4', uid, 'fa@funnel.test.local', 499, 'paid',     'manual_transfer',   null,  now() - interval '1 hour', now() - interval '1 hour', null, 'toeic_90', 'toeic'),
    ('FTEST5', uid, 'fd@funnel.test.local', 499, 'paid',     'Credit_CreditCard', true,  now() - interval '1 hour', now() - interval '1 hour', null, 'toeic_90', 'toeic'),
    ('FTEST6', uid, 'fe@funnel.test.local', 499, 'pending',  null,                null,  null, null, null, 'toeic_90', 'toeic'),
    ('FTEST7', uid, 'ff@funnel.test.local', 499, 'paid',     'manual_transfer',   null,  now() - interval '400 days', now() - interval '400 days', null, 'toeic_90', 'toeic');
  insert into public.entitlements (email, family, product_code, kind, days, starts_at, ends_at, source, order_no) values
    ('fa@funnel.test.local', 'toeic', 'toeic_90', 'period', 90, now(), now() + interval '90 days', 'order', 'FTEST1'),
    ('fc@funnel.test.local', 'toeic', 'toeic_90', 'period', 90, now(), now() + interval '90 days', 'order', 'FTEST3'),
    ('fa@funnel.test.local', 'toeic', 'toeic_90', 'period', 90, now(), now() + interval '180 days', 'order', 'FTEST4'),
    ('fd@funnel.test.local', 'toeic', 'toeic_90', 'period', 90, now(), now() + interval '90 days', 'order', 'FTEST5');
  execute 'select jsonb_object_agg("項目","數值") from (' || q || ') x' into a;
  for k in select jsonb_object_keys(exp) loop
    if (a->>k)::bigint - (b->>k)::bigint <> (exp->>k)::bigint then
      fails := fails || (k || ' 增加 ' || ((a->>k)::bigint - (b->>k)::bigint) || '，預期 ' || (exp->>k));
    end if;
  end loop;
  if (select count(*) from jsonb_object_keys(a)) <> 10 then fails := fails || ('項目數 ' || (select count(*) from jsonb_object_keys(a))); end if;
  if array_length(fails, 1) is null then raise exception 'FUNNEL_SPLIT_PASS: %', (select count(*) from jsonb_object_keys(exp)); end if;
  raise exception 'FUNNEL_SPLIT_FAIL: %', array_to_string(fails, ' | ');
end $$;
