# 綠界階段 A（伺服器端）驗收：測試專案＋綠界公開測試商店（2026-12-27）

範圍：只動測試專案 score-rescue-test。經由真正部署的 ecpay-create（v8）／ecpay-notify（v10）HTTP 端點；付款通知依綠界公開測試商店的檢查碼規則產生。
沒有真實交易、沒有扣款或退款、正式環境沒有動。退款以 postgres 執行 orders_mark_refunded（服務金鑰沒有這個權限，與正式流程相同）。
探針：supabase/test-probes/p4-ecpay-stage-a（執行後已改為 410 停用版）。結果取自探針回應、資料庫查詢與函式紀錄（不含 Email）。

| # | 情境 | 實際結果 | 判定 |
|---|---|---|---|
| A1 | 新會員信用卡付款成功 | 建單 created_new、金額 499、檢查碼正確；通知 paid；權益 period 90.00 天、連到訂單 | 符合 |
| A5 | 同一筆付款通知再送 3 次 | 3 次都 duplicate；notify_count 4；權益仍只有 1 筆 | 符合 |
| — | 已付費會員再建單 | created_renew（續購報價 499） | 符合 |
| A2 | ATM 取號 → 付款 | 取號 awaiting_payment（不開通）→ 付款 paid、90.00 天 | 符合 |
| A5 | 順序顛倒：付款後才到的取號通知 | awaiting_payment 記錄、訂單維持 paid、權益不變 | 符合 |
| A4 | 付款失敗（RtnCode 10100058） | 訂單 failed、沒有權益；同帳號可再建單（created_new） | 符合 |
| X1 | 金額不符（TradeAmt 1） | amount_mismatch、不開通 | 符合 |
| X2 | 模擬付款（SimulatePaid=1） | simulate_recorded、不開通 | 符合 |
| X3 | 偽造檢查碼 | HTTP 400 bad_mac、不記錄 | 符合 |
| X4 | 錯誤商店代號 | HTTP 400 bad_merchant | 符合 |
| A6 | 剩 60 天時續購 | 新權益到期＝原到期日＋90.00 天（距今 150.00 天）；訂單標記 possible_duplicate（30 分鐘內同商品第二筆，依設計待人工確認） | 符合 |
| A7 | 剩 5 天時續購 | 新權益到期＝原到期日＋90.00 天（距今 95.00 天）；同上標記 | 符合 |
| A8 | 永久會員建單 | already，不建立訂單 | 符合 |
| A9 | 付款後全額退款（orders_mark_refunded） | 訂單 refunded、權益撤銷（revoke_reason refund:訂單編號）、有效權益 0 | 符合 |
| A12 | 退款後綠界重送付款通知 | ignored_refunded、有效權益仍 0 | 符合 |

未在這次做（需要 Lo 手動，見統一回報）：
- 網頁端用綠界測試卡付款（信用卡號只能由 Lo 輸入，我不輸入任何卡號，即使是測試卡）。
- 綠界測試後台的 ATM「模擬付款」（需要登入綠界測試商店後台）。
- 超商代碼（A3）、第 8 天後部分退款（A10，方案 B 未核准）、ATM 退款人工匯款（A11，屬人工作業）。

臨時資料：帳號前綴 p4ecpay-20261227-。權益 8 筆已刪；帳號 7、訂單 10 的刪除在資料庫確認視窗逾時，待 Lo 回覆後再清除。
