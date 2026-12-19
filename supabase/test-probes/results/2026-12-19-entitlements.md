# 多產品與有效期限：測試環境驗收（2026-12-19 台北）

範圍：測試專案 `qxjrhqylsfuvdayazcfy`。正式 Supabase、正式網站、正式金流都沒有變動；正式售價不變（期間制商品建好但未上架）。

## 資料庫變更（測試專案已套用）
| migration | 內容 |
|---|---|
| `entitlements` | 新增 products、product_grants、entitlements、ent_reminders；orders 加商品代碼、系列、類型、升級原單；paid_users 改名 paid_users_legacy（凍結），同名檢視表顯示目前有效的多益資格；新函式 order_quote、ent_rechain、ent_start_trial、ent_due_reminders；orders_grant_paid／orders_mark_refunded／paid_access_check 改版 |
| `entitlements_fix_upgrade_ends` | 升級段落先給暫定到期日再重新排列（第一次執行回歸測試時發現） |
| `paid_users_view_chain_end` | 檢視表的到期日改為整串最後一天（端對端驗收發現原本只顯示目前這一段） |
| `ent_grant_manual` | 轉帳等人工開通指定商品 |
| `ent_start_trial_not_yet_public` | 學測體驗上線前，網頁不能呼叫體驗函式 |

套用前備份：測試專案 `backup_20261219.paid_users`（1 列）、`backup_20261219.orders`（5 列）。

## SQL 回歸測試 `supabase/tests/entitlements.test.sql`：ENT_TESTS_PASS（交易內執行後回滾）
| 案例 | 結果 |
|---|---|
| A 首次買 90 天 | 報價 299、類型 new；到期＝今天＋90 天 |
| B 有效期內續購 | 類型 renew；到期＝＋180 天；網站讀到的到期日也是 180 天（B3） |
| C 續購後升級 365 | 報價 200（499−原單實付 299）、原單＝第一筆；到期＝＋455 天；同一段不能再升級 |
| D 升級後退款 | 原單有升級單時不能直接退；先退升級單 → 回到 180 天 |
| E 多筆部分退款 | 退第一段 → 第二段從今天起算 90 天，資格仍有效 |
| F 退款但保留 | 標記退款、資格保留 |
| G 到期 | 到期後不再有效；再買從購買日起算；過期的段落不能升級 |
| H 重複付款 | 30 分鐘內同商品第二筆照常累加，標記 possible_duplicate；2 小時後的正常續購不標記 |
| I 既有永久會員 | 舊名單轉入的永久資格保留；期間制報價回 already；誤付款不開通、標記待退款；舊習慣 insert into paid_users 仍可開通 |
| J 升級單付款前原單已退款 | 不開通、標記 upgrade_invalid |
| K 系列獨立 | 學測通行證不開通多益；同一張通行證不能重買 |
| L 商品設定 | 未上架不能買；改價格後報價跟著變 |
| M 到期提醒 | 到期前 7 天、前 1 天各列出一次；寄過不重列；永久會員不提醒 |
| N 學測體驗 | 首次啟用起算 30 天；第二次回 trial_used；未驗證 Email 不能啟用 |
| O 權限檢查分系列 | 多益無資格、學測體驗中 → toeic=false、gsat=true |
| P 人工開通期間制 | 接在線上訂單之後（＋180 天）；delete from paid_users 只撤銷人工那段，線上訂單保留 |

權限檢查（交易內）：登入者只看得到自己的資格與上架商品；匿名查 paid_users 被拒；網頁身分無法自行新增資格。

## 端對端（實際部署的 ecpay-create v4／ecpay-notify v8，經 HTTP）
| # | 情境 | 結果 |
|---|---|---|
| 1 | 買 90 天（前端送 amount=1） | 200，金額 299、品名「英文助攻隊 多益 90 天衝刺版」、檢查碼正確 |
| 2 | 付款 | 1\|OK，開通，剩 90 天 |
| 3–4 | 續購＋付款 | 類型 renew，1\|OK；因與第一筆相隔 1 秒，標記 possible_duplicate（符合規則） |
| 5–6 | 升級 365＋付款 | 金額 200、品名含「升級補差額」；1\|OK |
| 7 | 再升級一次 | 409 no_upgrade_base |
| 8 | 付費內容（測試專案 paid-content 仍是舊版 v3） | 200：舊版函式在新資料庫照常運作 → 正式環境可先套資料庫、再換函式 |
| 9–10 | 買永久方案＋付款 | 金額 499；開通永久 |
| 11 | 永久會員再買 90 天 | 200 already，不建單 |
| 12 | 未上架商品 | 409 no_product |
| 13 | 商品代碼格式錯誤 | 400 bad_product |
| — | 清除 | 4 筆訂單、臨時會員、資格全部刪除；商品上架狀態恢復 |

第 2–6 步當時的「剩餘天數」顯示 90，發現檢視表只算目前這一段 → 已修正並加入回歸測試 B3（修正後實測 180 天）。

## 回滾演練
`supabase/migrations/manual/entitlements_rollback.sql` 在測試專案交易內完整執行後回滾：會員數 1 → 1、檢視表移除、所有新表與欄位移除，無錯誤。

## 單元測試
`node --test supabase/tests/*.test.mjs`：58 通過、0 失敗（綠界建單／通知 36、付費內容 17、到期提醒 5）。

## 注意
- 測試專案部署的 `_shared/ecpay.js` 是去掉註解的版本，程式邏輯與 repo 相同。
- 到期提醒函式 `entitlement-remind` 尚未部署、排程未建立（預設試跑模式；寄信需要 Brevo 金鑰與老師核准）。
