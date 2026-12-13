#!/usr/bin/env bash
# 部署前檢查（pages.yml 的 deploy job 在呼叫 deploy-pages 之前執行；PR 乾跑的 verify_pr job 也用同一支）。
#
# 完整模式（正式部署，預設）做兩件事，任何一件不確定就失敗，絕不冒充成功：
#   1. build 剛上傳的 artifact 已經「可見」而且正確：
#      本次 run 的 artifact 清單裡，名稱等於 ARTIFACT_NAME 的恰好一個；ID 等於 build 傳來的 ARTIFACT_ID；
#      未過期；大小大於 0。只看這個名稱——同一個 run 裡其他 attempt 的 artifact（名稱不同）不影響判斷。
#   2. 上線分支（PRODUCTION_BRANCH）目前的 HEAD 仍然是 build 整理的那個 commit（EXPECTED_SHA）。
#      否則拒絕部署：日後重跑舊的 workflow 不會把網站退回舊版本。部署前與 artifact 確認後各檢查一次。
#
# artifact-only 模式（ARTIFACT_ONLY=1）只做第 1 項，且只允許在 GITHUB_EVENT_NAME=pull_request 時使用：
#   PR 的建置 commit 本來就不是上線分支的 HEAD，所以不能做第 2 項。正式部署的 deploy job 不會設定這個變數，
#   在 push／workflow_run／workflow_dispatch 事件裡設定它會直接失敗，因此無法用它跳過 HEAD 檢查。
#
# 時間：artifact 的等待上限是 MAX_WAIT（預設 90 秒，每 POLL_INTERVAL=5 秒查一次）。每次 API 呼叫的逾時不會超過
# 「剩餘等待時間」，最後一次睡眠也不會超過剩餘時間；API 程序逾時後先 TERM、2 秒後 KILL，不會無限掛起。
# 前後兩次上線分支 HEAD 的查詢各自有 API_TIMEOUT（預設 20 秒）的上限，不計入這 90 秒。
#
# 只用 GitHub REST API（gh api，需要 GH_TOKEN；job 需要 contents: read 與 actions: read），不依賴匿名呼叫。
# 不刪除任何 artifact，也不重試 deploy-pages（那一步不在這支腳本裡）。
#
# 必要環境變數：GH_TOKEN GITHUB_REPOSITORY GITHUB_RUN_ID ARTIFACT_NAME ARTIFACT_ID
#               完整模式另需 PRODUCTION_BRANCH EXPECTED_SHA
# 選用：ARTIFACT_ONLY=1、EXPECT_RETENTION_DAYS=<天數>（核對 artifact 的 expires_at－created_at；PR 乾跑用）
# 可調整（預設值就是正式值）：POLL_INTERVAL=5、MAX_WAIT=90、API_TIMEOUT=20（單位都是秒）
# 測試用：GH_BIN（預設 gh）、SLEEP_CMD（預設 sleep）、TIMEOUT_BIN（預設 timeout）。
set -uo pipefail

GH_BIN="${GH_BIN:-gh}"
SLEEP_CMD="${SLEEP_CMD:-sleep}"
TIMEOUT_BIN="${TIMEOUT_BIN:-timeout}"
POLL_INTERVAL="${POLL_INTERVAL:-5}"
MAX_WAIT="${MAX_WAIT:-90}"
API_TIMEOUT="${API_TIMEOUT:-20}"
ARTIFACT_ONLY="${ARTIFACT_ONLY:-}"
EXPECT_RETENTION_DAYS="${EXPECT_RETENTION_DAYS:-}"
RETENTION_TOLERANCE_SECONDS=300

fail() { echo "::error::$*" >&2; exit 1; }
need() { [ -n "${!1:-}" ] || fail "缺少必要的環境變數 $1(usage error)"; }

for v in GH_TOKEN GITHUB_REPOSITORY GITHUB_RUN_ID ARTIFACT_NAME ARTIFACT_ID; do need "$v"; done
if [ -n "$ARTIFACT_ONLY" ]; then
  [ "$ARTIFACT_ONLY" = "1" ] || fail "ARTIFACT_ONLY 只接受 1(收到 $ARTIFACT_ONLY)"
  [ "${GITHUB_EVENT_NAME:-}" = "pull_request" ] || fail "artifact-only 模式只允許在 pull_request 事件使用(目前事件:${GITHUB_EVENT_NAME:-未設定}),正式部署不能跳過上線分支 HEAD 檢查"
else
  need PRODUCTION_BRANCH
  need EXPECTED_SHA
  [[ "$EXPECTED_SHA" =~ ^[0-9a-fA-F]{40}$ ]] || fail "EXPECTED_SHA 必須是 40 位 commit SHA:$EXPECTED_SHA"
  [[ "$PRODUCTION_BRANCH" =~ ^[A-Za-z0-9._/-]+$ ]] || fail "PRODUCTION_BRANCH 格式不正確:$PRODUCTION_BRANCH"
fi
[[ "$GITHUB_REPOSITORY" =~ ^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$ ]] || fail "GITHUB_REPOSITORY 格式不正確:$GITHUB_REPOSITORY"
[[ "$GITHUB_RUN_ID" =~ ^[0-9]+$ ]] || fail "GITHUB_RUN_ID 必須是數字:$GITHUB_RUN_ID"
[[ "$ARTIFACT_ID" =~ ^[0-9]+$ ]] || fail "ARTIFACT_ID 必須是數字(build 沒有傳來有效的 artifact ID):$ARTIFACT_ID"
[[ "$ARTIFACT_NAME" =~ ^[A-Za-z0-9._-]+$ ]] || fail "ARTIFACT_NAME 格式不正確:$ARTIFACT_NAME"
for v in POLL_INTERVAL MAX_WAIT API_TIMEOUT; do [[ "${!v}" =~ ^[0-9]+$ ]] || fail "$v 必須是非負整數:${!v}"; done
[ "$POLL_INTERVAL" -ge 1 ] || fail "POLL_INTERVAL 必須至少是 1 秒"
[ "$API_TIMEOUT" -ge 1 ] || fail "API_TIMEOUT 必須至少是 1 秒"
[ "$MAX_WAIT" -ge 1 ] || fail "MAX_WAIT 必須至少是 1 秒"
if [ -n "$EXPECT_RETENTION_DAYS" ]; then
  [[ "$EXPECT_RETENTION_DAYS" =~ ^[0-9]+$ ]] && [ "$EXPECT_RETENTION_DAYS" -ge 1 ] && [ "$EXPECT_RETENTION_DAYS" -le 90 ] || fail "EXPECT_RETENTION_DAYS 必須是 1–90 的整數:$EXPECT_RETENTION_DAYS"
fi

ERR_FILE="$(mktemp)"
OUT_FILE="$(mktemp)"
trap 'rm -f "$ERR_FILE" "$OUT_FILE"' EXIT

# api <逾時秒數> <路徑>:回應存到 $OUT_FILE;設定 API_RC 與 API_ERR(錯誤訊息,不含 token)。
# 不在子 shell 裡執行,所以全域變數會保留。逾時先 TERM,2 秒後 KILL(整個程序群組),所以不會無限掛起。
API_RC=0; API_ERR=""
api() {
  "$TIMEOUT_BIN" -k 2 "$1" "$GH_BIN" api "$2" >"$OUT_FILE" 2>"$ERR_FILE"
  API_RC=$?
  API_ERR="$(tr '\n' ' ' <"$ERR_FILE" | cut -c1-300)"
}

# 權限或找不到(401/403/404)不可能靠等待變好:立即失敗
auth_failure() { [[ "$API_ERR" =~ HTTP\ (401|403|404) ]]; }

check_head() {   # $1 = 階段名稱
  local head want
  api "$API_TIMEOUT" "repos/$GITHUB_REPOSITORY/branches/$PRODUCTION_BRANCH"
  if [ "$API_RC" -ne 0 ]; then
    fail "無法查詢上線分支 $PRODUCTION_BRANCH 的 HEAD($1;rc=$API_RC):$API_ERR"
  fi
  head="$(python3 -c 'import json,sys
try:
    d=json.load(sys.stdin)
    print(d["commit"]["sha"])
except Exception:
    sys.exit(3)' <"$OUT_FILE")" || fail "上線分支 HEAD 的回應不是有效的 JSON 或缺少 commit.sha($1)"
  head="$(printf '%s' "$head" | tr 'A-F' 'a-f')"
  want="$(printf '%s' "$EXPECTED_SHA" | tr 'A-F' 'a-f')"
  if [ "$head" != "$want" ]; then
    fail "上線分支 $PRODUCTION_BRANCH 的 HEAD($head)已不是本次建置的 commit($want),拒絕部署以免網站回退到舊版本(stale deploy,$1)"
  fi
  echo "上線分支 HEAD 與本次建置的 commit 相同($head,$1)"
}

# classify:讀 artifact 清單 JSON,印出 OK／WAIT／FAIL 與原因
classify() {
  python3 -c '
import json, sys
from datetime import datetime
name, aid, run, expect_days, tol = sys.argv[1], sys.argv[2], sys.argv[3], sys.argv[4], int(sys.argv[5])
try:
    d = json.load(sys.stdin)
except Exception:
    print("FAIL 回應不是有效的 JSON(invalid json)"); sys.exit(0)
arts = d.get("artifacts") if isinstance(d, dict) else None
total = d.get("total_count") if isinstance(d, dict) else None
if not isinstance(arts, list) or not isinstance(total, int):
    print("FAIL 回應缺少 artifacts／total_count(unexpected response)"); sys.exit(0)
if total > len(arts):
    print("FAIL artifact 清單超過一頁(%d > %d),不在預期內(unexpected pagination)" % (total, len(arts))); sys.exit(0)
m = [a for a in arts if isinstance(a, dict) and a.get("name") == name]
if not m:
    print("WAIT 目標 artifact %s 尚不可見(清單共 %d 個,其他名稱不計)" % (name, len(arts))); sys.exit(0)
if len(m) > 1:
    print("FAIL 目標名稱 %s 出現 %d 個 artifact(duplicate):%s" % (name, len(m), ", ".join("%s@%s" % (a.get("id"), a.get("created_at")) for a in m))); sys.exit(0)
a = m[0]
if str(a.get("id")) != aid:
    print("FAIL artifact ID 與 build 傳來的不一致(id mismatch):清單是 %s,build 傳來 %s" % (a.get("id"), aid)); sys.exit(0)
if a.get("expired") is not False:
    print("FAIL artifact 已過期或狀態不明(expired=%r)" % (a.get("expired"),)); sys.exit(0)
size = a.get("size_in_bytes")
if not isinstance(size, int) or isinstance(size, bool) or size <= 0:
    print("FAIL artifact 大小不是正整數(size=%r)" % (size,)); sys.exit(0)
wr = a.get("workflow_run")
if isinstance(wr, dict) and "id" in wr and str(wr["id"]) != run:
    print("FAIL artifact 屬於另一個 run(run mismatch):%s,本次 %s" % (wr["id"], run)); sys.exit(0)
life = ""
if expect_days:
    try:
        t0 = datetime.fromisoformat(str(a.get("created_at")).replace("Z", "+00:00"))
        t1 = datetime.fromisoformat(str(a.get("expires_at")).replace("Z", "+00:00"))
        secs = (t1 - t0).total_seconds()
    except Exception:
        print("FAIL 無法計算 artifact 的保存期限(retention unreadable):created_at=%r expires_at=%r" % (a.get("created_at"), a.get("expires_at"))); sys.exit(0)
    want = int(expect_days) * 86400
    if abs(secs - want) > tol:
        print("FAIL artifact 保存期限是 %.2f 天,不是預期的 %s 天(retention mismatch)" % (secs / 86400, expect_days)); sys.exit(0)
    life = ",保存 %.2f 天" % (secs / 86400)
print("OK artifact %s(ID %s,%d bytes,建立 %s,到期 %s%s)" % (name, aid, size, a.get("created_at"), a.get("expires_at"), life))
' "$ARTIFACT_NAME" "$ARTIFACT_ID" "$GITHUB_RUN_ID" "$EXPECT_RETENTION_DAYS" "$RETENTION_TOLERANCE_SECONDS"
}

if [ -z "$ARTIFACT_ONLY" ]; then check_head "部署前"; else echo "artifact-only 模式(僅 pull_request 事件):不檢查上線分支 HEAD"; fi

# ---- 等待 artifact:總時間上限 MAX_WAIT,不含前後的 HEAD 查詢 ----
START=$SECONDS
SLEPT=0
last="尚未查詢"
elapsed() {   # 取「實際經過」與「已安排的睡眠」中較大者:即使睡眠被替換成空操作,上限也一樣有效
  local w=$(( SECONDS - START ))
  [ "$SLEPT" -gt "$w" ] && w="$SLEPT"
  echo "$w"
}
polls=0
while :; do
  remaining=$(( MAX_WAIT - $(elapsed) ))
  if [ "$remaining" -le 0 ]; then
    fail "等待超過 ${MAX_WAIT} 秒上限,artifact $ARTIFACT_NAME 仍不可見或不正確(timeout)。最後狀態:$last"
  fi
  t="$API_TIMEOUT"; [ "$remaining" -lt "$t" ] && t="$remaining"   # API 逾時不超過剩餘時間
  polls=$(( polls + 1 ))
  api "$t" "repos/$GITHUB_REPOSITORY/actions/runs/$GITHUB_RUN_ID/artifacts?per_page=100&name=$ARTIFACT_NAME"
  if [ "$API_RC" -ne 0 ]; then
    if auth_failure; then fail "查詢 artifact 清單被拒絕(權限或找不到,rc=$API_RC):$API_ERR"; fi
    last="API 呼叫失敗(rc=$API_RC):$API_ERR"   # 逾時(124/137)或暫時性錯誤:有限度地等待,但絕不當成成功
  else
    result="$(classify <"$OUT_FILE")" || fail "判讀 artifact 清單時發生錯誤"
    case "$result" in
      OK*) echo "$result"; break ;;
      WAIT*) last="$result" ;;
      FAIL*) fail "${result#FAIL }" ;;
      *) fail "無法判讀的檢查結果:$result" ;;
    esac
  fi
  remaining=$(( MAX_WAIT - $(elapsed) ))
  if [ "$remaining" -le 0 ]; then
    fail "等待超過 ${MAX_WAIT} 秒上限,artifact $ARTIFACT_NAME 仍不可見或不正確(timeout)。最後狀態:$last"
  fi
  s="$POLL_INTERVAL"; [ "$remaining" -lt "$s" ] && s="$remaining"   # 睡眠不超過剩餘時間
  echo "$last;${s} 秒後重試(第 $polls 次查詢後,已等 $(elapsed)/${MAX_WAIT} 秒)"
  SLEPT=$(( SLEPT + s ))
  "$SLEEP_CMD" "$s"
done

if [ -z "$ARTIFACT_ONLY" ]; then
  check_head "artifact 確認後"
  echo "檢查通過:可以部署 $ARTIFACT_NAME(ID $ARTIFACT_ID)"
else
  echo "artifact-only 檢查通過:$ARTIFACT_NAME(ID $ARTIFACT_ID)"
fi
