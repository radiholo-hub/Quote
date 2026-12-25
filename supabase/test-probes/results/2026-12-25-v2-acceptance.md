# PR #114 第二輪驗收紀錄（2026-12-20 ～ 12-25，測試專案 score-rescue-test／qxjrhqylsfuvdayazcfy）

範圍：只動測試專案。未合併 PR、未正式部署、未修改正式資料庫（uzesrnvtbplloqqgmhcl）、未啟用正式金流、未寄任何信、未修改學測與教材。

## 1. 備份（12/20，套用第二輪 migration 前）
- 測試專案 schema `backup_20261220`：orders 5、products 5、product_grants、entitlements 1、ent_reminders、paid_users_legacy，
  以及函式定義 11、views、policies 3、table ACL、欄位、constraints 28、triggers。
- 還原演練：在可回滾的交易中重新執行 11 個函式定義 → `RESTORE_CHECK_OK functions_recreated=11`（交易回滾，不留變更）。

## 2. 第二輪 migration（12/20）
- 套用 `entitlements_v2_review_fixes`（= `supabase/migrations/20261218000000_entitlements.sql` 第二輪內容）。
- toeic_90 改為 NT$399／90 天；新增 toeic_180 NT$699／180 天（獨立商品＋product_grants，未覆蓋 toeic_365）；兩者維持未上架。

## 3. 回滾 → 重新套用（12/21）
回滾前建立情境：手動永久會員 rb-perm、已撤銷 rb-revoked、期間制 RBP1、重複付款 RBD1/RBD2（possible_duplicate）、
升級失效 RBU1（已退款）／RBU2（upgrade_invalid）、待付款期間制 RBW1。回滾前快照存於 `backup_20261220.pre_rollback_*`。

**執行 `supabase/migrations/manual/entitlements_rollback.sql`（真實執行）**
- paid_users 恢復為資料表；會員＝ radiholo、rb-dup、rb-period、rb-perm；**rb-revoked 未被恢復**。
- 訂單 11/11 與快照完全相同；審查狀態保留（RBD2 possible_duplicate、RBU2 upgrade_invalid）；entitlements 7/7 保留。
- 期間制會員回滾後暫列永久，清單存 `ent_rollback_bak.period_members`（rb-dup、rb-period）。
- 剩餘函式：orders_grant_paid、orders_mark_refunded、orders_record_notify、paid_access_check（2 參數）、paid_users_normalize；
  回滾後函式不再參照 products／entitlements（腳本內建檢查）。

**回滾狀態下端對端（rb-e2e-probe，部署 #108 版 ecpay-create）**
| 步驟 | 結果 |
|---|---|
| 付款前讀教材 | 403 |
| 建單 | 499、檢查碼正確 |
| 付款通知 | 1\|OK，成為會員 |
| 付款後讀教材 | 200 |
| 再建單 | already |
| 期間制待付款訂單 RBW1 付款 | 1\|OK，review=needs_manual，不開通 |
| 回滾期間手動新增 rb-mid | 成功 |
| 退款 SR2612210823560654 | 會員移除、訂單 refunded |
| 查詢 rb-perm／rb-revoked | true／false |

**重新套用（`entitlements_rollforward_final`）**
- paid_users 恢復為 view；會員＝ radiholo、rb-dup、rb-mid、rb-period、rb-perm（回滾前 4 位完全相同）。
- rb-mid 轉為 `permanent:legacy:回滾期間手動開通`；已撤銷、已退款者未恢復；沒有重複資格。
- 舊訂單 10/11 不變（RBW1 依預期變更）；審查：RBD2 possible_duplicate、RBU2 upgrade_invalid、RBW1 needs_manual。
- 重新套用後 SQL 兩組測試再次全數通過（V2 12／ENT 16）。

## 4. 新版端對端（12/21，ent-e2e-probe，經實際部署的 HTTP 端點）
臨時上架 toeic_90／toeic_180，結束後恢復（PRODUCTS_RESTORED ok=true）。

| 步驟 | 結果 |
|---|---|
| 0 付款前讀教材（新版 paid-content） | 403 |
| 1 買 90 天 | 200、399、品名「英文助攻隊 多益 90 天方案」、檢查碼正確、快照 period/90/toeic |
| 2 付款 | 1\|OK、paid、剩 90 天 |
| 3a 教材資料檔 | 200（56,882 bytes） |
| 3b 影片票證＋分段 | 票證 200、串流 206、bytes 0-1023/3076275 |
| 4 升級 180 天 | 200、補差額 300、快照 grant_days 90 |
| 5 付款前把 toeic_180 改成 200 天後付款 | 1\|OK、剩 180 天（依建單快照，不受商品變更影響） |
| 6 再升級 | 409 no_upgrade_base |
| 7 續購 90 天 | 200、399、kind renew |
| 8 付款 | 1\|OK、剩 270 天（review possible_duplicate：同商品一分鐘內兩筆付款，仍開通、交老師確認） |
| 9 期間制上架時買永久方案 | 409 no_product |
| 10 未上架商品 | 409 no_product |
| 11 提醒函式不帶密語 | 403 |

退款驗證（SQL）：三段期間 3/21 → 6/19 → 9/17 依序排列；三筆全部退款後會員資格 0、三段皆 revoked。

## 5. 提醒信防重寄（12/23，僅模擬，未寄信）
| 檢查 | 結果 |
|---|---|
| 第一次登記 | status=sending |
| 同一封再登記 | 23505 拒絕（不重寄） |
| 寄送失敗 → 釋放 | 剩 0 筆 |
| 釋放後重試登記 | 成功 |
| 已寄出後再登記 | 23505 拒絕 |
| 寄出成功但標記失敗（保留 sending） | 再執行 23505 拒絕（不重寄） |
| 清除測試列 | 剩 0 筆 |
另有單元測試 5 項（remind.test.mjs）：失敗重試、標記失敗不重寄、同時執行、登記失敗不寄、Edge Function 原始碼檢查。

## 6. 臨時資料清除（12/25，依明確識別碼，未整表清空）
- 訂單 10：RBD1、RBD2、RBP1、RBU1、RBU2、RBW1、SR2612210823560654、SR2612210831500QUW、SR26122108315402LF、SR26122108315509BM
- 會員資格 10：entitlements id 85–91、129–131
- 舊會員名單 4：rb-dup、rb-period、rb-perm、rb-mid（@test.local）
- 登入帳號 2：ent2-1797813105771@example.com、rb-e2e-1797812633060@example.com
- 每項刪除筆數先驗證（不符即中止交易），全部符合。

清除後核對：
- 原 5 筆訂單逐筆與 `backup_20261220.orders` 相同（IDENTICAL ×5）；新增欄位 grant_* 在舊訂單皆為 null（舊訂單照商品開通的相容路徑）。
- 原 1 筆會員資格（id 1）與備份相同；paid_users = radiholo@gmail.com（permanent）；舊會員名單＝ radiholo@gmail.com。
- auth 使用者只剩 radiholo@gmail.com；ent_reminders 0；test.local／example.com 殘留 0。
- 商品：toeic_full 499 上架；toeic_90 399／90 天 未上架；toeic_180 699／180 天 未上架；toeic_365 499 未上架；gsat_trial、gsat_pass_117 未上架。
- 探測函式 ent-e2e-probe、rb-e2e-probe 已停用（回 410）。
- 保留：`backup_20261220`（第二輪前備份）、`ent_rollback_bak`（回滾腳本自動備份，含當時測試帳號的副本），供審查；是否刪除待老師決定。

## 7. 測試環境與程式版本一致
12/25 以 repo 檔案原樣重新部署（ecpay-notify 先前仍是舊版共用檔、entitlement-remind 先前是精簡版信件內容），之後逐檔比對 sha256：
- ecpay-create v7、ecpay-notify v9、paid-content v5、entitlement-remind v2：index.ts 與 _shared/*.js 共 8 檔 **完全相同**。
- 重新部署後快速檢查：paid-content 未登入 401、ecpay-create 未登入 401、ecpay-notify 錯誤檢查碼 400、entitlement-remind 無密語 403。
- 資料庫：本 PR 新增或修改的 12 個函式本體與 migration 檔一致（去註解、去空白後 md5 比對）。

## 8. 自動測試
| 測試 | 結果 |
|---|---|
| SQL entitlements_v2.test.sql | V2_TESTS_PASS: 12（舊版：12 項中 8 項失敗，見 2026-12-20-v2-old-version-failures.txt） |
| SQL entitlements.test.sql | ENT_TESTS_PASS: 16 |
| Node（supabase/tests/*.test.mjs） | 65 pass／0 fail（舊版：新增 7 項失敗） |
| 網站完整測試（score-rescue/tests） | 250 passed／36 skipped／0 failed（skipped 為需要 private 付費檔或音檔的既有測試，CI 相同） |
| 網站 test_ecpay_checkout.py | 23 passed（舊版 index.html 跑新測試：8 失敗、1 通過） |

既有測試未刪除、未放寬斷言；舊測試只改 setup（標註「12/20 setup」）：價格 fixture、時間平移整段、期間制商品上架時暫停 view 新增、P 段建立 auth 使用者。
