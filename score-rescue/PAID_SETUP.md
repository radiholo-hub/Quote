# 付費與使用統計設定(Supabase)

> **適用範圍（2026-12-26 更新）**：下面「90 天方案」各節適用於套用 `20261218000000_entitlements.sql` 與
> `20261226053453_launch_b_90d.sql` 之後的資料庫。目前只有測試專案（score-rescue-test）套用；
> 正式專案（score-rescue）套用前，正式站仍用最後一節「舊流程（正式專案套用前）」。
> 每段 SQL 都在測試專案用測試帳號實際跑過（`supabase/tests/ops_handbook.test.sql`，跑完全部回滾，不留資料）。

## 方案（90 天）
- 上架商品只有 `toeic_90`：**Score Rescue 多益救分計畫**，NT$499，使用 90 天，一次付款，不自動續訂、不自動扣款。
- 價格、天數、是否上架都在資料表 `products`（網站只顯示，不決定金額）；網頁讀不到商品時不顯示價格，也不顯示轉帳帳號。
- 到期前 7 天網站顯示續購提示；續購的 90 天接在原到期日之後。
- 既有永久會員（舊「一次買斷」）權益保留：網站顯示永久會員說明，報價會回 `already`，不能再購買。

## 賣出一個時（人工轉帳開通）
1. 買家轉帳後在 LINE 回報：**轉帳帳號末五碼 + 要用來登入的 Email**。請他先用這個 Email 在網站登入一次（開通要綁定帳號）。
2. 核對銀行入帳（金額 NT$499、末五碼）。
3. Supabase → **SQL Editor** 執行（把 Email 與備註換掉）：
   ```sql
   select * from public.ent_grant_manual('student@example.com', 'toeic_90', '轉帳 12/26 末五碼 12345');
   ```
   - `result = granted`：已開通，`ends_at` 是新的到期時間。
   - `result = granted_flagged`：已開通（接在原到期日之後），但 30 分鐘內同一人買過同商品，訂單標記 `possible_duplicate`，請確認是不是重複付款。
   - 出現 `no account for ...`：買家還沒用這個 Email 登入過，請他先登入一次再執行。
   - 出現 `cannot grant ... already`：他是永久會員，不需要購買，請退回款項。
   - 出現 `cannot grant ... no_product`：商品沒有上架或代碼打錯（只有 `toeic_90` 可開）。
4. 告訴買家「已開通，用那個 Email 登入就會自動解鎖」；已在登入狀態的請他重新整理。

**不要再用 Table Editor 新增 `paid_users`**：套用新版資料庫後 `paid_users` 是檢視表，直接新增會被擋下並提示改用 `ent_grant_manual`。

## 查一位會員目前的資格
```sql
select product_code, kind, starts_at, ends_at, source, order_no, revoked_at, revoke_reason
  from public.entitlements where email = lower('student@example.com') order by starts_at;
```

## 退款
1. 先把錢退給買家：信用卡在綠界後台刷退；ATM 或轉帳以匯款退還。
2. 找到訂單編號（人工轉帳是 `MT` 開頭）：
   ```sql
   select trade_no, amount, status, payment_type, paid_at, granted_at, review
     from public.orders where email = lower('student@example.com') order by created_at desc;
   ```
3. 標記退款並撤銷那一段資格：
   ```sql
   select * from public.orders_mark_refunded('MT2612261200001234');
   ```
   - `revoked = true`：已撤銷；後面若有續購的期間，會自動往前接續。
   - 有升級訂單時要先退升級那一筆（第一階段沒有升級）。
   - 重複付款只退多付的那一筆：標記那一筆即可，其他期間不受影響。
4. 用「查一位會員目前的資格」確認到期日正確。
5. 舊永久會員（沒有訂單、只在舊付費名單）要退款時：`delete from public.paid_users where email = lower('student@example.com');`
   這會撤銷這個 Email **所有人工開通的資格**（舊名單、手動、轉帳訂單），並把他的轉帳訂單都標記為已退款；線上付款的資格不受影響。
   他若同時有 90 天轉帳訂單，請改用 `orders_mark_refunded` 逐筆處理；執行前先用「查一位會員目前的資格」確認。

## 每日對帳（建議每天一次）
1. 已付款但還沒開通（應為 0；有的話先查原因再處理）：
   ```sql
   select trade_no, amount, payment_type, paid_at, review from public.orders
    where status = 'paid' and granted_at is null order by paid_at;
   ```
2. 需要人工判斷的訂單（重複付款、可能重複、升級無效、需人工處理）：
   ```sql
   select trade_no, amount, payment_type, review, paid_at from public.orders
    where review is not null and status = 'paid' order by paid_at;
   ```
3. 綠界金額不符（應為 0）：
   ```sql
   select trade_no, amount, rtn_code, created_at from public.orders where status = 'amount_mismatch';
   ```
4. 前一天確認收款與銀行或綠界明細逐筆核對（台灣時間；不含綠界模擬付款）：
   ```sql
   select trade_no, amount, payment_type, paid_at at time zone 'Asia/Taipei' as paid_tw, status
     from public.orders
    where status in ('paid', 'refunded') and paid_at is not null and coalesce(simulate_paid, false) = false
      and (paid_at at time zone 'Asia/Taipei')::date = (now() at time zone 'Asia/Taipei')::date - 1
    order by paid_at;
   ```
5. 期間合計（線上付款、人工轉帳、開通、退款、淨收款分開）：`supabase/queries/score_rescue_funnel.sql` 第二段。

查詢結果含 Email 時只在 SQL Editor 看，不要截圖外傳或貼到聊天群組。

## 舊流程（正式專案套用前）
正式專案目前仍是舊資料庫（沒有 `products`、`orders`、`entitlements`）：
- 開通：Supabase → **Table Editor** → `paid_users` → **Insert row**，填 `email`（買家登入的 Email）與 `note`。
- 退款／收回：Table Editor → `paid_users` → 刪除那一列，他下次登入或重新整理就恢復免費。
- 正式套用新版資料庫之後，改用上面的 90 天流程，不要再新增 `paid_users`。

## 看使用統計
SQL Editor 執行:
```sql
-- 各種事件被觸發的次數
select name, count(*) as n from public.events group by name order by n desc;

-- 最近 7 天,每天做診斷、完成 Day 1、開啟付款說明的次數
select date_trunc('day', created_at at time zone 'Asia/Taipei')::date as day, name, count(*) as n
from public.events
where created_at > now() - interval '7 days'
  and name in ('diag_start','diag_done','day_1','day_3','buy_modal_open','login_sent')
group by 1, 2 order by 1 desc, 2;
```
事件名稱:`diag_start` 開始診斷、`diag_done` 完成診斷、`explain_view` 看解析、`drill_start` 開始補強、`day_1`…`day_30` 完成第幾天、`bonus_review_done` 完成錯題回顧體驗(已停用,只剩舊紀錄)、`buy_modal_open` 開啟付款說明、`login_open` / `login_sent` 開啟登入 / 寄出登入信、`exam_start` 開始模擬試題。
同一個分頁(同一次瀏覽)每種事件只記一次;不記錄 Email 或任何個人資料。

## 要知道的限制
- 付費資格由伺服器判斷,使用者無法自己改成已付費。
- 但 **Day 8 之後的題目與模擬試題內容仍寫在網頁檔裡**,懂程式的人可以直接從原始碼取得;要真正保護內容,需要把題目移到伺服器、驗證付費後才傳送。
- `events` 表允許任何人新增(否則匿名使用者無法被統計),所以有人可能灌入垃圾資料;統計數字請當作粗略參考。

## 音檔改用官方 Azure AI Speech(收費前請做)
1. 註冊 Azure → 建立「Speech」資源(定價層選 Free F0 若有提供),記下 **金鑰** 與 **區域**(如 eastasia)。
2. GitHub repo → Settings → Secrets and variables → Actions → New repository secret,新增:
   - `AZURE_SPEECH_KEY`:金鑰
   - `AZURE_SPEECH_REGION`:區域
3. 刪掉 `score-rescue/audio/` 裡的舊 mp3(用 edge-tts 產的),到 Actions → Generate audio → Run workflow 重新產生。
   沒設定這兩個 secret 時,程式會退回非官方 edge-tts,僅適合試用。
4. 價格與免費額度請以 Azure 官網最新為準。

## events 限流
`setup.sql` 已加上「全站每分鐘最多 60 筆」的限制,更新後請在 SQL Editor 再執行一次整份檔案。
