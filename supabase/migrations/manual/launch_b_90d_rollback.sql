-- 回復 20261227000000_launch_b_90d.sql：把 toeic 系列 4 個商品還原成套用前的原值。
-- 依 ops_backup.products_launch_b_20261227 還原 title、price、active、note、updated_at；
-- 不動其他商品、不動訂單與會員資格；備份表保留不刪除。
-- 已在上架期間建立的訂單不受影響：訂單建單時已固定金額與天數，付款後仍依當時內容開通。

begin;

do $chk$
begin
  if to_regclass('ops_backup.products_launch_b_20261227') is null then
    raise exception 'rollback_launch_b: 找不到備份表，請改用文件中的固定值回復 SQL';
  end if;
  if (select count(*) from ops_backup.products_launch_b_20261227) <> 4 then
    raise exception 'rollback_launch_b: 備份列數不是 4';
  end if;
end $chk$;

update public.products p
   set title = b.title, price = b.price, active = b.active, note = b.note, updated_at = b.updated_at
  from ops_backup.products_launch_b_20261227 b
 where p.code = b.code;

do $post$
begin
  if exists (select 1 from public.products p
               join ops_backup.products_launch_b_20261227 b on b.code = p.code
              where (p.title, p.price, p.active, p.note, p.kind, p.days, p.family)
                    is distinct from (b.title, b.price, b.active, b.note, b.kind, b.days, b.family)) then
    raise exception 'rollback_launch_b: 還原結果與備份不符';
  end if;
end $post$;

commit;

-- 備用（只適用測試專案 score-rescue-test，值取自 12/26 唯讀查詢）：備份表遺失時使用
-- begin;
-- update public.products set title='英文助攻隊 多益 90 天方案', price=399, active=false, note='定價 C（12/20）；未上架', updated_at='2026-12-20 01:16:08.401045+00' where code='toeic_90';
-- update public.products set title='英文助攻隊 多益完整方案', price=499, active=true, note='現行一次買斷方案', updated_at='2026-12-19 14:37:13.232569+00' where code='toeic_full';
-- update public.products set active=false where code in ('toeic_180','toeic_365');
-- commit;
