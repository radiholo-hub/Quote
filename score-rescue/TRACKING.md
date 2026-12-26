# Score Rescue 轉換追蹤：事件與統計定義（2026-12-26，指令 5）

主站（score-rescue/index.html）與詞性前測／小課頁（score-rescue/pos/）共用同一套事件表 `public.events` 與同一份定義。
唯讀統計 SQL：`supabase/queries/score_rescue_funnel.sql`。

## 每筆事件記什麼
| 欄位 | 內容 | 說明 |
|---|---|---|
| name | 事件名稱 | 只允許 `^[a-z0-9_]{1,40}$` |
| created_at | 時間 | 資料庫自動填入 |
| vid | 匿名代碼 | 瀏覽器隨機產生的 16 位十六進位（localStorage `sr_vid`），主站與前測頁共用；不和帳號連結，清除瀏覽器資料就換新 |
| src | 來源 | 網址 `src`／`utm_source` 參數優先（例如前測方案卡片連到主站帶 `src=pos_result`），否則沿用同一分頁先前的來源，都沒有時依來源網站分類（direct、internal、google、facebook、line、instagram、threads、other）；只允許 `^[a-z0-9_]{1,24}$` |

不記錄：Email、密碼、帳號 id、作答內容、完整網址或任何敏感個資。事件表只能新增、不能讀（網站角色沒有讀取權限），全站每分鐘最多 60 筆。
同一個分頁、同一種事件只記一次（sessionStorage `ev_<name>`）。

## 哪裡不會寫入
- 只有正式網址 `radiholo-hub.github.io` 會送出事件；其他網址（含預覽站、file://、本機）一律不送。
- `?debug=1`：只在畫面右上角列出事件，不送出；`?notrack=1`：這個瀏覽器之後都不送（`?notrack=0` 取消）。
- 自動測試一律用假 Supabase，不連任何資料庫；驗收截圖另外關閉事件。
- 正式資料庫還沒有 vid、src 欄位時，網站會自動改送只有事件名稱的紀錄（不會漏記，也不會報錯）。

## 漏斗 8 步
| # | 步驟 | 計算方式 |
|---|---|---|
| 1 | 訪客 | 事件 `home_view`（主站首頁）、`pos_view`（前測頁）；以不重複 vid 計 |
| 2 | 前測開始 | `pos_pretest_start`（15 題詞性前測） |
| 3 | 前測完成 | `pos_pretest_done` |
| 4 | 方案曝光 | `pricing_seen`（主站方案區）、`result_plan_seen`（30 題診斷結果的方案按鈕）、`pos_plan_view`（前測結果頁方案卡片，一半以上出現在畫面上） |
| 5 | 方案點擊 | `result_plan_click`、`pos_plan_click`、`buy_modal_open`（任何購買按鈕打開購買視窗） |
| 6 | 結帳開始 | `ecpay_start`（線上付款建單；目前 ECPAY_ON=false 不會出現）、`line_pay_click`（看得到轉帳資訊時按「轉帳後加官方 LINE 回報」）。方案未確認（載入中或讀不到）時同一顆按鈕記為 `line_ask_click`（只是詢問），不算結帳開始 |
| 7 | 付款成功 | 只看後端訂單：`orders.paid_at` 在期間內、狀態 paid 或 refunded、不含人工轉帳 |
| 8 | 會員開通成功 | 只看後端訂單：`orders.granted_at` 在期間內，且有對應的 `entitlements.order_no`（含人工轉帳訂單） |

付款與開通不採用任何網頁事件（網頁的 `ecpay_back` 只代表從綠界頁面返回，不代表付款成功）。

## 注意
- 第 1～6 步是「瀏覽器」數，不是「人」數：同一個人換裝置或清除瀏覽器資料會算成不同 vid。
- 2026-12-26 以前的事件沒有 vid／src；統計 SQL 另外列出沒有 vid 的事件筆數。
- vid／src 欄位目前只加在測試專案（migration `20261226062255_events_vid_src`）；正式專案套用需另行核准，並在正式資料庫備份與還原驗證完成之後。
