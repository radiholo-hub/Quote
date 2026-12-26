-- Score Rescue 轉換統計（唯讀）。12/26 指令 5；12/26 補強 B4、B6。定義見 score-rescue/TRACKING.md。
-- 只用 select，不寫入任何資料；不輸出 Email、帳號 id 或任何個資（只輸出筆數與金額合計）。
-- 使用方式：在 SQL Editor 分別執行下面兩段查詢；要改期間，修改各段最上面的 params。
-- 第一段需要 events.vid／events.src 欄位（migration 20261226062255_events_vid_src；目前只套用到測試專案）。
--
-- 重要限制（B6）：
--   第一段的每一步都是「該期間內有這個事件的不重複瀏覽器數」，各步驟各自計算，不是同一群人的逐步轉換；
--   同一人換瀏覽器、清除瀏覽器資料會算成不同瀏覽器。第二段訂單與會員只看後端資料，目前和瀏覽器代碼（vid）沒有關聯，
--   所以不能用這兩段算出「某個瀏覽器從進站到付款的完整路徑」，也不能把兩段的數字直接相除當成精確轉換率。

-- ============ 第一段：瀏覽行為（事件）============
with params as (
  select (now() - interval '30 days') as since, now() as until
),
ev as (
  select e.name, e.vid, e.created_at
    from public.events e, params p
   where e.created_at >= p.since and e.created_at < p.until
),
steps(step_no, step, names) as (values
  (1, '訪客',     array['home_view', 'pos_view']),
  (2, '前測開始', array['pos_pretest_start']),
  (3, '前測完成', array['pos_pretest_done']),
  (4, '方案曝光', array['pricing_seen', 'result_plan_seen', 'pos_plan_view']),
  (5, '方案點擊', array['result_plan_click', 'pos_plan_click', 'buy_modal_open']),
  (6, '結帳開始', array['ecpay_start', 'line_pay_click'])   -- line_ask_click（方案未確認時的詢問）不算
)
select s.step_no                                       as "步驟",
       s.step                                          as "名稱",
       count(distinct ev.vid)                          as "不重複瀏覽器數（各步獨立計算）",
       count(ev.name)                                  as "事件筆數",
       count(ev.name) filter (where ev.vid is null)    as "無代碼事件筆數"
  from steps s left join ev on ev.name = any (s.names)
 group by s.step_no, s.step
 order by s.step_no;

-- ============ 第二段：付款與開通（只看後端訂單與權益，B4）============
-- 訂單數與會員數分開：一位會員可能有多筆訂單（續購、重複付款）。
-- 金額以訂單 amount（新台幣元）計；目前資料表沒有部分退款欄位，退款一律以整筆訂單金額計。
-- 收款與退款各自依付款日（paid_at）、退款日（refunded_at）落在期間內計算（現金基礎），
-- 所以「實際淨收款」＝期間內確認收款 − 期間內退款，可能包含期間前付款、期間內退款的訂單。
-- 排除綠界模擬付款（simulate_paid = true）。舊付費名單（paid_users）沒有訂單，不在訂單數內。
with params as (
  select (now() - interval '30 days') as since, now() as until
),
o as (
  select o.*,
         (o.payment_type = 'manual_transfer')                     as manual,
         (o.status in ('paid', 'refunded') and o.paid_at is not null) as confirmed
    from public.orders o
   where coalesce(o.simulate_paid, false) = false
),
pay as (
  select
    count(*) filter (where confirmed and not manual and paid_at >= p.since and paid_at < p.until)               as online_paid_orders,
    count(*) filter (where confirmed and manual     and paid_at >= p.since and paid_at < p.until)               as manual_confirmed_orders,
    count(*) filter (where confirmed                and paid_at >= p.since and paid_at < p.until)               as all_confirmed_orders,
    coalesce(sum(amount) filter (where confirmed and paid_at >= p.since and paid_at < p.until), 0)              as confirmed_amount,
    count(*) filter (where status = 'refunded' and refunded_at >= p.since and refunded_at < p.until)            as refunded_orders,
    coalesce(sum(amount) filter (where status = 'refunded' and refunded_at >= p.since and refunded_at < p.until), 0) as refunded_amount,
    count(distinct email) filter (where confirmed and paid_at >= p.since and paid_at < p.until)                 as paying_members
    from o, params p
),
gr as (
  select count(*)                as granted_orders,
         count(distinct o.email) as granted_members
    from o, params p
   where o.granted_at >= p.since and o.granted_at < p.until
     and exists (select 1 from public.entitlements e where e.order_no = o.trade_no)
)
select '線上付款成功（訂單數）'           as "項目", online_paid_orders::bigint      as "數值" from pay
union all select '人工轉帳確認成功（訂單數）',      manual_confirmed_orders        from pay
union all select '全部確認付款（訂單數）',          all_confirmed_orders           from pay
union all select '確認付款（不重複會員數）',        paying_members                 from pay
union all select '成功開通（訂單數）',              granted_orders                 from gr
union all select '成功開通（不重複會員數）',        granted_members                from gr
union all select '已退款（訂單數）',                refunded_orders                from pay
union all select '確認收款金額（元）',              confirmed_amount               from pay
union all select '退款金額（元）',                  refunded_amount                from pay
union all select '實際淨收款（元）',                confirmed_amount - refunded_amount from pay;

-- 依來源（src）分組（不重複瀏覽器數，各欄獨立計算）
-- with params as (select now() - interval '30 days' as since)
-- select coalesce(src, 'unknown') as src,
--        count(distinct vid) filter (where name in ('home_view', 'pos_view'))                       as visitors,
--        count(distinct vid) filter (where name = 'pos_pretest_done')                               as pretest_done,
--        count(distinct vid) filter (where name in ('result_plan_click', 'pos_plan_click', 'buy_modal_open')) as plan_click
--   from public.events, params
--  where created_at >= params.since
--  group by 1 order by visitors desc;
