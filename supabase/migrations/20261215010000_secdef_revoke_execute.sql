-- 收緊兩個 SECURITY DEFINER 函式的執行權限（正式專案 12/13 唯讀檢查時發現）
-- 這兩個函式只該由資料庫本身觸發：
--   events_throttle()：events 寫入前的觸發器（每分鐘超過 60 筆丟棄）
--   rls_auto_enable()：事件觸發器 ensure_rls（新建 public 資料表自動開啟 RLS）
-- 觸發器與事件觸發器執行時不檢查呼叫者的 EXECUTE 權限，所以撤銷後照常運作；
-- 只是網頁身分（anon／authenticated）不能再經由 RPC 直接呼叫它們。
-- 已在測試專案以相同結構驗證：撤銷後匿名寫入 events 仍成功、觸發器照常運作；直接呼叫被拒（permission denied）。
revoke execute on function public.events_throttle() from public, anon, authenticated;
revoke execute on function public.rls_auto_enable() from public, anon, authenticated;

-- 資料庫安全檢查（Supabase Advisor）另一項：paid_users_normalize 沒有固定 search_path。
-- 函式只用 lower()／trim()（pg_catalog 內建），固定為空不影響行為；測試專案已驗證大小寫與空白仍正確正規化。
alter function public.paid_users_normalize() set search_path = '';
