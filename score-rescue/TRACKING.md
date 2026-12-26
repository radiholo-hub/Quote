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
第 1～6 步看瀏覽行為（事件），第 7～8 步看後端訂單；兩邊目前沒有關聯（訂單沒有記錄 vid），各自計算。

| # | 步驟 | 計算方式 | 單位 |
|---|---|---|---|
| 1 | 訪客 | 事件 `home_view`（主站首頁）、`pos_view`（前測頁） | 不重複瀏覽器數 |
| 2 | 前測開始 | `pos_pretest_start`（15 題詞性前測） | 不重複瀏覽器數 |
| 3 | 前測完成 | `pos_pretest_done` | 不重複瀏覽器數 |
| 4 | 方案曝光 | `pricing_seen`（主站方案區）、`result_plan_seen`（30 題診斷結果的方案按鈕）、`pos_plan_view`（前測結果頁方案卡片，一半以上出現在畫面上） | 不重複瀏覽器數 |
| 5 | 方案點擊 | `result_plan_click`、`pos_plan_click`、`buy_modal_open`（任何購買按鈕打開購買視窗） | 不重複瀏覽器數 |
| 6 | 結帳開始 | `ecpay_start`（線上付款建單；目前 ECPAY_ON=false 不會出現）、`line_pay_click`（看得到轉帳資訊時按「轉帳後加官方 LINE 回報」）。方案未確認（載入中或讀不到）時同一顆按鈕記為 `line_ask_click`（只是詢問），不算結帳開始 | 不重複瀏覽器數 |
| 7 | 付款成功 | 後端訂單，分開列出（見下表） | 訂單數／會員數 |
| 8 | 會員開通成功 | 後端訂單：`orders.granted_at` 在期間內，且有對應的 `entitlements.order_no` | 訂單數／會員數 |

付款與開通不採用任何網頁事件（網頁的 `ecpay_back` 只代表從綠界頁面返回，不代表付款成功）。

### 付款與開通（`score_rescue_funnel.sql` 第二段，只看後端資料）
| 項目 | 定義 |
|---|---|
| 線上付款成功（訂單數） | 狀態 paid 或 refunded、有付款時間、不是人工轉帳（`payment_type <> 'manual_transfer'`），付款時間在期間內 |
| 人工轉帳確認成功（訂單數） | 同上，但 `payment_type = 'manual_transfer'`（`orders_grant_manual` 建立的 MT 訂單） |
| 全部確認付款（訂單數） | 上面兩項合計 |
| 確認付款（不重複會員數） | 上面訂單的不重複 Email 數（只輸出數字） |
| 成功開通（訂單數／不重複會員數） | 開通時間在期間內，且有對應的權益紀錄 |
| 已退款（訂單數） | 狀態 refunded、退款時間在期間內 |
| 確認收款金額、退款金額、實際淨收款（元） | 依付款日與退款日各自計算（現金基礎）；淨收款＝確認收款－退款。目前沒有部分退款欄位，退款以整筆金額計 |

一律排除綠界模擬付款（`simulate_paid = true`）。舊付費名單（`paid_users`）沒有訂單，不在訂單數內。
測試：`supabase/tests/funnel_split.test.sql`（建立可識別的測試訂單、比對增加量，最後回滾）。

## 統計的限制（不得宣稱可追蹤個人完整成交路徑）
- 第 1～6 步每一步都是「該期間內有這個事件的不重複瀏覽器數」，各步獨立計算，不是同一群人的逐步轉換。
- 同一個人換裝置、換瀏覽器或清除瀏覽器資料會算成不同 vid；`?notrack=1`、廣告阻擋、超過每分鐘上限的事件不會記到。
- 訂單沒有記錄 vid，所以目前無法把某位付款會員對回他的瀏覽紀錄或來源；第 6 步與第 7 步的數字不能直接相除當成精確付款轉換率。
- 2026-12-26 以前的事件沒有 vid／src；統計 SQL 另外列出沒有 vid 的事件筆數。
- vid／src 欄位目前只加在測試專案（migration `20261226062255_events_vid_src`）；正式專案套用需另行核准，並在正式資料庫備份與還原驗證完成之後。

## 原始來源 first_src（B5，提案，尚未實作、不新增資料庫欄位）
問題：`src` 是「目前來源」。例如從 Threads 進前測頁（src＝threads），點前測方案卡片進主站後，主站事件記為 `pos_result`，主站事件本身看不出原本來自 Threads。

最小方案（不改網站、不加欄位）：同一個瀏覽器在主站與前測頁共用 vid，所以「原始來源」可以在統計時由同一 vid 最早的事件推回來：
```sql
-- 每個 vid 的原始來源＝它最早一筆、來源不是站內（internal、pos_result）的事件來源
with first as (
  select distinct on (vid) vid, src as first_src
    from public.events
   where vid is not null and src is not null and src not in ('internal', 'pos_result')
   order by vid, created_at
)
select coalesce(f.first_src, 'unknown') as first_src,
       count(distinct e.vid) filter (where e.name in ('pos_plan_click', 'buy_modal_open')) as plan_click
  from public.events e left join first f using (vid)
 where e.vid is not null
 group by 1 order by 2 desc;
```
限制：最早那筆事件必須有記到（例如前測頁 `pos_view`）；清除瀏覽器資料後 vid 會換新，原始來源就斷掉。
之後若要更準：網站在 localStorage 另存第一次的來源（`sr_first_src`，只寫一次），並在事件多送一個 `first_src` 欄位；這需要新增資料庫欄位，須另行核准。

## 每分鐘 60 筆上限（B7，評估，未調整）
- 現況：`events_throttle` 觸發器在寫入前數「全站過去 1 分鐘」的事件數，達 60 筆就直接丟掉新事件（不回錯誤，網站也不會重送）。正式專案與測試專案相同。
- 正式事件量（2026-12-26 唯讀查詢，正式專案 2026-10-10～12-23）：共 489 筆、有事件的分鐘 326 分鐘，單一分鐘最多 7 筆；達 30 筆、60 筆的分鐘都是 0。
- 一位完成前測的訪客大約送出 6～10 筆（前測頁約 6 筆、主站約 3 筆），分散在幾分鐘內；同時有約 30 位以上正在操作的訪客才可能接近上限。
- 結論：以目前流量不會漏記。若之後貼文帶來短時間大量訪客，超過上限的事件會被靜默丟掉、無法事後補回，漏斗會被低估，而且不會有任何提示。
- 建議（都需另行核准，屬資料庫變更）：改為「每個 vid 每分鐘上限＋較高的全站上限」，或另記被丟掉的筆數以便察覺；調整前可用唯讀查詢監看每分鐘最高筆數是否接近 60。
