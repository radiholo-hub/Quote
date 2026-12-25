-- 到期提醒排程（不在自動套用的 migrations 內；需老師核准後，在要啟用的專案 SQL Editor 手動執行）。
-- 每天台灣時間 09:05（UTC 01:05）呼叫 entitlement-remind 一次。只是「每天寄提醒」，不是保活工作。
-- 執行前：
--   1) 在 Vault 建立兩個秘密（不要寫在這個檔案裡）：
--        select vault.create_secret('<專案網址>', 'remind_url');            -- 例：https://xxxx.supabase.co
--        select vault.create_secret('<與 REMIND_CRON_SECRET 相同的值>', 'remind_cron_secret');
--   2) 需要 pg_cron、pg_net 擴充功能（Supabase 免費方案可用）。
create extension if not exists pg_cron;
create extension if not exists pg_net;

select cron.schedule('entitlement-remind-daily', '5 1 * * *', $$
  select net.http_post(
    url := (select decrypted_secret from vault.decrypted_secrets where name = 'remind_url') || '/functions/v1/entitlement-remind',
    headers := jsonb_build_object('Content-Type', 'application/json',
               'x-cron-secret', (select decrypted_secret from vault.decrypted_secrets where name = 'remind_cron_secret')),
    body := '{}'::jsonb, timeout_milliseconds := 20000);
$$);

-- 回滾：select cron.unschedule('entitlement-remind-daily');
