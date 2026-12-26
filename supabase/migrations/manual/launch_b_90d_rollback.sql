-- 回復 migration 20261226053453_launch_b_90d（第一階段上架：toeic_90 NT$499／90 天）：把 toeic 系列 4 個商品還原成套用前的原值。
-- 版本對照：測試專案 score-rescue-test 的 migration 紀錄為 20261226053453／launch_b_90d；repo 檔案為
--   supabase/migrations/20261226053453_launch_b_90d.sql。12/26 草稿階段的檔名 20261227000000_launch_b_90d.sql 是同一份內容
--   （另有外層 begin／commit），已不再使用；已套用的 migration 歷史不改寫。
-- 在 SQL Editor 整份執行（本檔自帶 begin／commit，不要用 apply_migration 執行）。任何檢查不符都會整份取消，不會寫入。
--
-- 依 ops_backup.products_launch_b_20261227 還原 title、price、active、note、updated_at；
-- 不動其他商品、不動訂單與會員資格；備份表保留不刪除。
-- 已在上架期間建立的訂單不受影響：訂單建單時已固定金額與天數，付款後仍依當時內容開通。
--
-- 12/26 指令 2 後續修正：
--   1. 防覆蓋：執行前確認 4 個商品仍是 migration 套用後的狀態；若之後有人改過（價格、名稱、上架），停止，不覆蓋新的設定。
--   2. 確認實際還原筆數必須是 4，並逐欄比對還原結果。

begin;

do $chk$
begin
  if to_regclass('ops_backup.products_launch_b_20261227') is null then
    raise exception 'rollback_launch_b: 找不到備份表，請改用文件中的固定值回復 SQL';
  end if;
  if (select count(*) from ops_backup.products_launch_b_20261227) <> 4
     or (select count(distinct code) from ops_backup.products_launch_b_20261227
          where code in ('toeic_90','toeic_full','toeic_180','toeic_365')) <> 4 then
    raise exception 'rollback_launch_b: 備份表不是 4 個 toeic 商品各一列';
  end if;
  -- 防覆蓋：目前必須仍是 launch_b_90d 套用後的狀態
  if not exists (select 1 from public.products
                  where code = 'toeic_90' and title = 'Score Rescue 多益救分計畫' and price = 499 and days = 90
                    and kind = 'period' and active) then
    raise exception 'rollback_launch_b: toeic_90 已不是套用後的設定（名稱、價格、天數或上架被改過），停止以免覆蓋新的設定';
  end if;
  if exists (select 1 from public.products where code in ('toeic_full','toeic_180','toeic_365') and active) then
    raise exception 'rollback_launch_b: toeic_full／toeic_180／toeic_365 已有商品重新上架，停止以免覆蓋新的設定';
  end if;
  if exists (select 1 from public.products p join ops_backup.products_launch_b_20261227 b on b.code = p.code
              where (p.kind, p.days, p.family) is distinct from (b.kind, b.days, b.family)) then
    raise exception 'rollback_launch_b: 商品種類、天數或系列與備份不同，停止以免覆蓋新的設定';
  end if;
end $chk$;

do $restore$
declare n int;
begin
  update public.products p
     set title = b.title, price = b.price, active = b.active, note = b.note, updated_at = b.updated_at
    from ops_backup.products_launch_b_20261227 b
   where p.code = b.code;
  get diagnostics n = row_count;
  if n <> 4 then
    raise exception 'rollback_launch_b: 實際還原 % 列，應為 4 列', n;
  end if;
  raise notice 'rollback_launch_b: 已還原 % 列', n;
end $restore$;

do $post$
begin
  if exists (select 1 from public.products p
               join ops_backup.products_launch_b_20261227 b on b.code = p.code
              where (p.title, p.price, p.active, p.note, p.updated_at, p.kind, p.days, p.family, p.sort, p.valid_until)
                    is distinct from (b.title, b.price, b.active, b.note, b.updated_at, b.kind, b.days, b.family, b.sort, b.valid_until)) then
    raise exception 'rollback_launch_b: 還原結果與備份不符';
  end if;
end $post$;

commit;

-- 備用（只適用測試專案 score-rescue-test，值取自 12/26 套用前查詢）：備份表遺失時使用
-- begin;
-- update public.products set title='英文助攻隊 多益 90 天方案', price=399, active=false, note='定價 C（12/20）；未上架', updated_at='2026-12-20 01:16:08.401045+00' where code='toeic_90';
-- update public.products set title='英文助攻隊 多益完整方案', price=499, active=true, note='現行一次買斷方案', updated_at='2026-12-19 14:37:13.232569+00' where code='toeic_full';
-- update public.products set active=false where code in ('toeic_180','toeic_365');
-- commit;
