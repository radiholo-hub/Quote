-- 第一階段商品上架：Score Rescue 多益救分計畫（toeic_90，NT$499，90 天，一次付款，不自動續訂）
-- Lo 12/26 核准的商品設定。新增的獨立 migration，不修改既有 migration。
--
-- 只更動 toeic 系列 4 個商品（toeic_90、toeic_full、toeic_180、toeic_365）的 title、price、active、note、updated_at。
-- 不動 gsat 系列、不動 product_grants、不動 orders、entitlements、paid_users。
-- 整份在同一個交易內：前置檢查或結果檢查任一不符就整份取消，不留下任何變更。
-- 修改前把 4 列原值存進 ops_backup.products_launch_b_20261227（不對外開放），回復 SQL 依此還原。
--
-- 套用方式：SQL Editor 整份執行（含 begin／commit）。
-- 若改用 apply_migration：該工具自己包交易，送出時去掉最前面的 begin; 與最後的 commit;（推定，套用前先做可回滾的乾跑確認）。

-- 交易：Supabase 套用 migration 時會把整份包在同一個交易內（12/26 以失敗探測確認，失敗整份還原），
-- 因此本檔不另寫 begin／commit，避免內層 commit 提早提交。測試專案 12/26 以版本 20261226053453 套用。

-- 0) 前置檢查
do $pre$
begin
  if (select count(*) from public.products
       where code in ('toeic_90','toeic_full','toeic_180','toeic_365') and family = 'toeic') <> 4 then
    raise exception 'launch_b: 預期 4 個 toeic 商品都存在';
  end if;
  if not exists (select 1 from public.products
                  where code = 'toeic_90' and kind = 'period' and days = 90 and valid_until is null) then
    raise exception 'launch_b: toeic_90 不是 90 天期間制商品';
  end if;
  if not exists (select 1 from public.products where code = 'toeic_full' and kind = 'permanent') then
    raise exception 'launch_b: toeic_full 不是永久商品';
  end if;
  if exists (select 1 from public.products where code in ('toeic_180','toeic_365') and kind <> 'period') then
    raise exception 'launch_b: toeic_180／toeic_365 種類不符';
  end if;
  if not exists (select 1 from public.product_grants where product_code = 'toeic_90' and family = 'toeic') then
    raise exception 'launch_b: toeic_90 缺少 toeic 開通設定（product_grants）';
  end if;
  if to_regclass('ops_backup.products_launch_b_20261227') is not null then
    raise exception 'launch_b: 備份表已存在，可能已套用過；請先確認狀態，不要重複執行';
  end if;
end $pre$;

-- 1) 備份 4 列原值（不對外開放）
create schema if not exists ops_backup;
revoke all on schema ops_backup from public, anon, authenticated;
create table ops_backup.products_launch_b_20261227 as
  select p.*, now() as backed_up_at
    from public.products p
   where p.code in ('toeic_90','toeic_full','toeic_180','toeic_365');
revoke all on ops_backup.products_launch_b_20261227 from public, anon, authenticated;

-- 2) 上架 toeic_90
update public.products
   set title = 'Score Rescue 多益救分計畫',
       price = 499,
       active = true,
       note = '第一階段唯一上架商品（12/26 核准）：NT$499、90 天、一次付款、不自動續訂',
       updated_at = now()
 where code = 'toeic_90';

-- 3) 永久方案停止新購買（既有永久會員、歷史訂單、退款、待付款訂單不受影響）
update public.products
   set active = false,
       note = coalesce(note, '') || '｜12/26 起停止新購買（期間制上架）',
       updated_at = now()
 where code = 'toeic_full' and active;

-- 4) 其他期間制商品維持未上架（目前已是 false 時不會更動任何資料）
update public.products
   set active = false, updated_at = now()
 where code in ('toeic_180','toeic_365') and active;

-- 5) 結果檢查
do $post$
begin
  if (select count(*) from public.products where family = 'toeic' and active) <> 1 then
    raise exception 'launch_b: toeic 系列應只有 1 個上架商品';
  end if;
  if not exists (select 1 from public.products
                  where code = 'toeic_90' and active and price = 499 and days = 90 and kind = 'period'
                    and title = 'Score Rescue 多益救分計畫') then
    raise exception 'launch_b: toeic_90 結果不符';
  end if;
  if exists (select 1 from public.products where code in ('toeic_full','toeic_180','toeic_365') and active) then
    raise exception 'launch_b: 其他 toeic 商品仍在上架';
  end if;
  if (select count(*) from ops_backup.products_launch_b_20261227) <> 4 then
    raise exception 'launch_b: 備份列數不是 4';
  end if;
end $post$;

