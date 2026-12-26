-- Score Rescue 轉換漏斗統計（唯讀）。12/26 指令 5。定義見 score-rescue/TRACKING.md。
-- 只用 select，不寫入任何資料；不輸出 Email、帳號 id 或任何個資（訂單只輸出筆數）。
-- 使用方式：在 SQL Editor 執行；要改期間，修改最上面的 params。
-- 需要 events.vid／events.src 欄位（migration 20261226062255_events_vid_src；目前只套用到測試專案）。

with params as (
  select (now() - interval '30 days') as since, now() as until
),
ev as (
  select e.name, e.vid, coalesce(e.src, 'unknown') as src, e.created_at
    from public.events e, params p
   where e.created_at >= p.since and e.created_at < p.until
),
steps(step_no, step, names) as (values
  (1, '訪客',     array['home_view', 'pos_view']),
  (2, '前測開始', array['pos_pretest_start']),
  (3, '前測完成', array['pos_pretest_done']),
  (4, '方案曝光', array['pricing_seen', 'result_plan_seen', 'pos_plan_view']),
  (5, '方案點擊', array['result_plan_click', 'pos_plan_click', 'buy_modal_open']),
  (6, '結帳開始', array['ecpay_start', 'line_pay_click'])
),
ev_steps as (
  select s.step_no, s.step,
         count(ev.name)                             as events,          -- 事件筆數（同一分頁同一種事件只記一次）
         count(distinct ev.vid)                     as visitors,        -- 不重複瀏覽器（有 vid 的紀錄）
         count(ev.name) filter (where ev.vid is null) as events_without_vid
    from steps s left join ev on ev.name = any (s.names)
   group by s.step_no, s.step
),
paid as (   -- 7. 付款成功：以後端訂單為準（線上付款的 paid、退款前曾付款的 refunded，不含人工轉帳）
  select count(*) as n
    from public.orders o, params p
   where o.paid_at >= p.since and o.paid_at < p.until
     and o.status in ('paid', 'refunded')
     and coalesce(o.payment_type, '') <> 'manual_transfer'
),
granted as (   -- 8. 會員開通成功：以後端訂單為準（已開通且產生權益的訂單，含人工轉帳；不含重複付款、升級無效）
  select count(*) as n
    from public.orders o, params p
   where o.granted_at >= p.since and o.granted_at < p.until
     and exists (select 1 from public.entitlements e where e.order_no = o.trade_no)
)
select step_no, step, events, visitors, events_without_vid from ev_steps
union all select 7, '付款成功（後端訂單）', (select n from paid), null, null
union all select 8, '會員開通成功（後端訂單）', (select n from granted), null, null
order by step_no;

-- 依來源（src）分組的前測與方案點擊（不重複瀏覽器數）
-- with params as (select now() - interval '30 days' as since)
-- select coalesce(src, 'unknown') as src,
--        count(distinct vid) filter (where name in ('home_view', 'pos_view'))                       as visitors,
--        count(distinct vid) filter (where name = 'pos_pretest_done')                               as pretest_done,
--        count(distinct vid) filter (where name in ('result_plan_click', 'pos_plan_click', 'buy_modal_open')) as plan_click
--   from public.events, params
--  where created_at >= params.since
--  group by 1 order by visitors desc;
