# 單字／片語詞條的獨立簽核（docs/gsat/vocab-signoffs/）

本資料夾放「新詞條」的獨立簽核檔，一個詞條一個檔：`word-<詞條 id>.json`、`phrase-<片語 id>.json`。**目前沒有任何簽核檔，這是預期狀態**：repository 內只有 legacy 基準（59 個單字、10 個片語、41 個字族，見 `docs/gsat/vocab-legacy/vocab-legacy-snapshot.json`），尚未加入任何新詞條。

## 規則（由 `tools/gsat_vocab_signoff.py check` 與 `tools/gsat_public_vocab.py` 強制，網站整理與 CI 都會執行）
- 公開 repository 不接受非 legacy 的草稿：不在快照內的詞條／片語，必須 `status: "reviewed"` 且有本資料夾的有效簽核，否則整理失敗（fail-closed）。
- 題目簽核（`docs/gsat/signoffs/`）不能代替詞條簽核；單字與片語各自簽核。
- 簽核檔欄位只允許：`schema`、`kind`、`id`、`fingerprint`、`reviewer`、`reviewedAt`、`method`、`scope`、`notes`。
- `fingerprint` 是詞條公開欄位（排除 `status` 與 `reviewer`／`reviewedAt`／`reviewNotes`／`aiFlags`）加上公開字族成員 id 的雜湊；內容一改，簽核即失效，須重新審核，不會自動重簽。
  狀態欄位不入指紋，所以 draft→reviewed 的狀態轉換不會改變指紋；狀態本身由檢查器獨立驗證。
- `reviewer` 必須是人（不可為 AI）；詞條的 `reviewer`／`reviewedAt` 必須與簽核一致。
- 簽核文字不得宣稱「逐項人工審閱」、「已核對 KK」或「已完成音檔試聽」。實際審核方式請如實寫在 `method`（例如：AI 輔助內容審查＋負責人最終核准），範圍寫在 `scope`。
- 公開欄位為白名單，未知欄位（含巢狀）一律拒絕；內部審核欄位只允許在詞條最上層，公開輸出會剝除。

## 擴充 legacy 字族
不得為了讓新成員公開而修改基準快照。新成員須獨立簽核；若 legacy 字族新增成員會影響既有詞條所關聯、且已簽核的題目，檢查會明確失敗（`python3 tools/gsat_vocab_signoff.py impact` 可列出受影響範圍），必須另案處理，不會自動重簽。

## 未公開的教材
尚未核准的草稿、證據與評分資料**不得放進本 repository**（repository 是公開的，部署隔離不等於保密）。請放在 repository 之外，核准後才加入。
