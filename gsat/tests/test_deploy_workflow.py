"""部署流程（.github/workflows/pages.yml 與 tools/wait_for_pages_artifact.sh）的測試。

不需要瀏覽器、不連網：workflow 用文字結構檢查（CI 映像沒有 YAML 套件，所以只看縮排與固定字串），
檢查腳本用假的 gh 與假的 sleep 驅動，驗證它在各種 API 回應下「只在確實正確時才成功」。"""
import json
import os
import pathlib
import re
import shutil
import subprocess
import time

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
WF = ROOT / '.github' / 'workflows' / 'pages.yml'
SCRIPT = ROOT / 'tools' / 'wait_for_pages_artifact.sh'

SHA = 'a' * 40
OTHER_SHA = 'b' * 40
RUN = '4242'
NAME = 'github-pages-1'
AID = '1001'


# ------------------------------------------------------------------ workflow 結構（文字層級）
def text():
    return WF.read_text(encoding='utf8')


def job_lines(name):
    """第 name 個 job 的所有行（jobs: 底下 2 格縮排的 key 到下一個 2 格縮排 key 之前）。"""
    lines = text().splitlines()
    start = next(i for i, l in enumerate(lines) if l == f'  {name}:')
    end = next((j for j in range(start + 1, len(lines)) if re.match(r'^  [A-Za-z_-]+:\s*$', lines[j])), len(lines))
    return [l for l in lines[start:end] if not l.lstrip().startswith('#')]            # 註解不算（註解可能提到其他 job 的名稱）


def job_text(name):
    return '\n'.join(job_lines(name))


def block(lines, key, indent):
    """縮排 indent 格的 `key:` 之下、更深縮排的內容，回傳 {子鍵: 值}。"""
    out, inside = {}, False
    for l in lines:
        if re.match(rf'^ {{{indent}}}{re.escape(key)}:\s*$', l):
            inside = True
            continue
        if inside:
            m = re.match(rf'^ {{{indent + 2}}}([A-Za-z_-]+):\s*(.*)$', l)
            if m:
                out[m.group(1)] = m.group(2).strip()
            elif l.strip() and not l.startswith(' ' * (indent + 2)):
                break
    return out


def test_workflow_keeps_name_triggers_and_only_official_action_versions():
    t = text()
    assert t.splitlines()[0] == 'name: Deploy site'                                         # 名稱不變（audio.yml 的 workflow_run 依名稱 Generate audio，這裡也被其他東西引用）
    on = t.split('\npermissions:')[0]
    assert re.search(r'^  push:\n    branches: \[claude/daily-quotes-website-lbh2wi\]$', on, re.M)
    assert re.search(r'^  workflow_run:\n    workflows: \["Generate audio"\]\n    types: \[completed\]\n    branches: \[claude/daily-quotes-website-lbh2wi\]$', on, re.M)
    assert re.search(r'^  workflow_dispatch:$', on, re.M)
    assert 'pull_request_target' not in t                                                    # 不使用 pull_request_target
    # 唯一允許的 secret：聽力模考私有倉庫的唯讀 token，而且只出現在「非 PR」才執行的步驟（PR 乾跑拿不到、也不會取用）
    assert re.findall(r'secrets\.(\w+)', t) == ['LISTENING_READ_TOKEN']
    lis = t.split('- name: Checkout listening mock (private)')[1].split('- name: Stage listening mock')[0]
    assert "if: github.event_name != 'pull_request' && vars.LISTENING_REF != ''" in lis and 'persist-credentials: false' in lis
    # 聽力開關：整理網站時先延後，等聽力頁（可能）放進來之後一律執行開關（沒有聽力頁就換回上線前文案）
    b = job_text('build')
    assert "        run: bash tools/stage_site.sh _site\n        env:\n          LISTENING_DEFER: '1'\n" in b
    sw = b.index('- name: Apply listening switch\n        run: python3 tools/listening_switch.py _site\n')
    assert b.index('- name: Stage listening mock') < sw < b.index('actions/upload-pages-artifact')
    uses = sorted(re.findall(r'uses: (\S+)', t))
    assert uses == sorted(['actions/checkout@v4', 'actions/checkout@v4', 'actions/checkout@v4', 'actions/checkout@v4', 'actions/configure-pages@v5', 'actions/upload-pages-artifact@v3', 'actions/deploy-pages@v4'])   # 版本不變、只用官方 actions


def test_build_and_deploy_are_separate_jobs_and_deploy_needs_build():
    jobs = re.findall(r'^  ([A-Za-z_-]+):\s*$', text().split('\njobs:\n')[1], re.M)
    assert jobs == ['build', 'deploy', 'verify_pr']
    assert re.search(r'^    needs: build$', job_text('deploy'), re.M)
    assert 'needs:' not in job_text('build')
    # 各自只做自己的事：build 整理並上傳，deploy 只部署（不整理、不上傳、不重建）
    assert 'upload-pages-artifact' in job_text('build') and 'deploy-pages' not in job_text('build') and 'configure-pages' not in job_text('build')
    d = job_text('deploy')
    assert 'deploy-pages' in d and 'configure-pages' in d
    assert 'upload-pages-artifact' not in d and 'stage_site.sh' not in d


def test_permissions_are_minimal_and_deploy_rights_never_reach_build():
    assert block(text().splitlines(), 'permissions', 0) == {'contents': 'read'}
    assert block(job_lines('build'), 'permissions', 4) == {'contents': 'read'}
    assert block(job_lines('deploy'), 'permissions', 4) == {'contents': 'read', 'actions': 'read', 'pages': 'write', 'id-token': 'write'}
    assert block(job_lines('verify_pr'), 'permissions', 4) == {'contents': 'read', 'actions': 'read'}         # PR 驗證：只讀
    b = job_text('build')
    assert 'pages: write' not in b and 'id-token' not in b and 'actions:' not in b
    v = job_text('verify_pr')
    assert 'pages:' not in v and 'id-token' not in v and 'write' not in v


def test_production_and_pr_dry_run_concurrency_are_isolated():
    t = text()
    m = re.search(r"^concurrency:\n  group: (.+)\n  cancel-in-progress: true$", t, re.M)
    assert m, 'concurrency 必須保留 cancel-in-progress: true'
    expr = m.group(1)
    # 正式部署（push／workflow_run／workflow_dispatch）的 group 就是 pages；只有 pull_request 才換成自己的 group
    assert expr == "${{ github.event_name == 'pull_request' && format('pages-pr-{0}', github.event.pull_request.number) || 'pages' }}"
    pr_group = 'pages-pr-7'
    assert pr_group != 'pages' and pr_group.startswith('pages-pr-')


def test_pull_request_dry_run_never_deploys_and_covers_the_four_files():
    t = text()
    m = re.search(r"^  pull_request:\n    branches: \[claude/daily-quotes-website-lbh2wi\]\n    paths:\n((?:      - '.+'\n)+)", t, re.M)
    assert m
    assert re.findall(r"'(.+)'", m.group(1)) == ['.github/workflows/pages.yml', 'tools/wait_for_pages_artifact.sh', 'gsat/tests/test_deploy_workflow.py', '.github/workflows/gsat-tests.yml']   # 本輪四個檔案
    assert re.search(r"^    if: github.event_name != 'pull_request'$", job_text('deploy'), re.M)   # PR 事件跳過 deploy，不會建立 github-pages deployment
    # build 在 PR 乾跑也要實際跑；唯一的條件是聽力模考兩個步驟（PR 乾跑不取用私有教材）
    assert re.findall(r'^\s+if: (.+)$', job_text('build'), re.M) == ["github.event_name != 'pull_request' && vars.LISTENING_REF != ''"] * 2
    assert 'environment:' not in job_text('build')


def test_verify_pr_job_is_a_read_only_artifact_check_that_cannot_deploy():
    v = job_text('verify_pr')
    assert re.search(r"^    if: github.event_name == 'pull_request'$", v, re.M)                      # 只在 PR 事件執行
    assert re.search(r'^    needs: build$', v, re.M)
    assert 'environment:' not in v                                                                  # 不建立 github-pages environment／deployment
    for forbidden in ('configure-pages', 'deploy-pages', 'upload-pages-artifact', 'stage_site.sh', 'id-token', 'pages:', 'write'):
        assert forbidden not in v, forbidden                                                        # 不部署、不重建、不重新上傳、沒有寫入權限
    assert re.search(r'^          ARTIFACT_NAME: \$\{\{ needs.build.outputs.artifact_name \}\}$', v, re.M)     # 同一個 build artifact 的名稱與 ID
    assert re.search(r'^          ARTIFACT_ID: \$\{\{ needs.build.outputs.artifact_id \}\}$', v, re.M)
    assert re.search(r"^          ARTIFACT_ONLY: '1'$", v, re.M)
    assert re.search(r"^          EXPECT_RETENTION_DAYS: '7'$", v, re.M)                              # 實際核對保存期限是 7 天
    assert re.search(r'^          GH_TOKEN: \$\{\{ github.token \}\}$', v, re.M)
    assert 'bash tools/wait_for_pages_artifact.sh' in v                                             # 與正式部署同一支腳本
    assert 'run_attempt' not in v


def test_production_deploy_can_never_use_the_artifact_only_mode():
    d = job_text('deploy')
    assert 'ARTIFACT_ONLY' not in d and 'EXPECT_RETENTION_DAYS' not in d                           # deploy 不設定 artifact-only
    assert 'ARTIFACT_ONLY' not in '\n'.join(l for l in text().splitlines() if l.startswith('env:') or l.startswith('  PRODUCTION_BRANCH'))   # 也不在 workflow 層級設定


def test_stage_command_retention_and_artifact_naming():
    t = text()
    assert t.count('bash tools/stage_site.sh _site') == 1
    assert re.search(r'^      - name: Stage site files\n        run: bash tools/stage_site.sh _site$', job_text('build'), re.M)   # 指令一字不動
    assert re.search(r'^          retention-days: 7$', job_text('build'), re.M)
    assert 'path: _site' in job_text('build')
    code = '\n'.join(l for l in t.splitlines() if not l.lstrip().startswith('#'))             # 不算註解
    assert code.count('run_attempt') == 1                                                    # 只有 build 的 meta 步驟用 run_attempt 命名一次
    assert 'run_attempt' in job_text('build') and 'run_attempt' not in '\n'.join(l for l in job_lines('deploy') if not l.lstrip().startswith('#'))   # deploy 不可用目前的 attempt 重算名稱


def test_deploy_uses_exactly_the_artifact_name_id_and_commit_that_build_passed():
    b, d = job_text('build'), job_text('deploy')
    assert re.search(r'^      artifact_name: \$\{\{ steps.meta.outputs.artifact_name \}\}$', b, re.M)
    assert re.search(r'^      artifact_id: \$\{\{ steps.upload.outputs.artifact_id \}\}$', b, re.M)       # 上傳步驟實際回報的 ID
    assert re.search(r'^      commit_sha: \$\{\{ steps.meta.outputs.commit_sha \}\}$', b, re.M)
    assert re.search(r'^        id: upload$|^      - id: upload$', b, re.M)
    assert re.search(r'^          name: \$\{\{ steps.meta.outputs.artifact_name \}\}$', b, re.M)           # 上傳的名稱就是 outputs 的名稱
    assert re.search(r'^          artifact_name: \$\{\{ needs.build.outputs.artifact_name \}\}$', d, re.M)   # deploy-pages 指定同一個名稱
    assert re.search(r'^          ARTIFACT_NAME: \$\{\{ needs.build.outputs.artifact_name \}\}$', d, re.M)
    assert re.search(r'^          ARTIFACT_ID: \$\{\{ needs.build.outputs.artifact_id \}\}$', d, re.M)
    assert re.search(r'^          EXPECTED_SHA: \$\{\{ needs.build.outputs.commit_sha \}\}$', d, re.M)
    assert re.search(r'^          ref: \$\{\{ needs.build.outputs.commit_sha \}\}$', d, re.M)               # checkout 只取 build 整理的那個 commit
    assert re.search(r'^          GH_TOKEN: \$\{\{ github.token \}\}$', d, re.M)
    assert 'bash tools/wait_for_pages_artifact.sh' in d
    # 檢查要在 deploy-pages 之前；page_url 仍由 deployment step 提供給 environment
    assert d.index('wait_for_pages_artifact.sh') < d.index('actions/deploy-pages@v4')
    assert re.search(r'^      url: \$\{\{ steps.deployment.outputs.page_url \}\}$', d, re.M) and re.search(r'^      name: github-pages$', d, re.M)
    assert re.search(r'^      - id: deployment$', d, re.M)


# ------------------------------------------------------------------ 檢查腳本：靜態
def test_script_constants_and_it_never_deletes_or_recomputes_the_attempt():
    s = SCRIPT.read_text(encoding='utf8')
    assert 'POLL_INTERVAL="${POLL_INTERVAL:-5}"' in s and 'MAX_WAIT="${MAX_WAIT:-90}"' in s and 'API_TIMEOUT="${API_TIMEOUT:-20}"' in s
    assert 'run_attempt' not in s.lower() and 'RUN_ATTEMPT' not in s                         # 不依目前 attempt 重算名稱
    assert re.search(r'DELETE|--method|-X ', s) is None                                      # 只讀，不刪除 artifact、不改任何東西
    assert 'deploy-pages' not in s.replace('#', '').split('set -uo pipefail')[1]             # 不在腳本裡重試 deploy-pages
    assert subprocess.run(['bash', '-n', str(SCRIPT)]).returncode == 0


# ------------------------------------------------------------------ 檢查腳本：行為（假 gh、假 sleep）
def art(name=NAME, id=AID, size=2048, expired=False, run=RUN, created='2026-12-10T02:27:58Z', expires='2026-12-17T02:27:52Z'):
    return {'id': int(id), 'name': name, 'size_in_bytes': size, 'expired': expired, 'created_at': created,
            'expires_at': expires, 'workflow_run': {'id': int(run)}}


def listing(*arts):
    return {'total_count': len(arts), 'artifacts': list(arts)}


def branch(sha=SHA):
    return {'name': 'claude/daily-quotes-website-lbh2wi', 'commit': {'sha': sha}}


FAKE_GH = r'''#!/bin/sh
D="$FAKE_DIR"
[ -f "$D/ignore_term" ] && trap '' TERM
echo "$*" >> "$D/calls"
case "$*" in
  *"/branches/"*) kind=b ;;
  *"/artifacts"*) kind=a ;;
  *) echo "unexpected call: $*" >&2; exit 99 ;;
esac
n=0; [ -f "$D/${kind}_n" ] && n=$(cat "$D/${kind}_n"); n=$((n+1)); echo "$n" > "$D/${kind}_n"
pick() { if [ -f "$D/${kind}_$n.$1" ]; then echo "$D/${kind}_$n.$1"; else echo "$D/${kind}_last.$1"; fi; }
[ -f "$(pick delay)" ] && sleep "$(cat "$(pick delay)")"
rc=0; [ -f "$(pick rc)" ] && rc=$(cat "$(pick rc)")
[ -f "$(pick err)" ] && cat "$(pick err)" >&2
[ "$rc" -ne 0 ] && exit "$rc"
cat "$(pick json)"
'''
FAKE_SLEEP = '#!/bin/sh\necho "$@" >> "$FAKE_DIR/sleeps"\n'
FAKE_TIMEOUT = '#!/bin/sh\necho "$@" >> "$FAKE_DIR/timeouts"\nexec ' + (shutil.which('timeout') or 'timeout') + ' "$@"\n'


class Env:
    """一個假的 GitHub：artifacts／branches 各給一串回應（最後一個會一直重複）。用 make() 建立。"""

    def run(self, **over):
        env = {k: v for k, v in os.environ.items() if k not in ('GH_TOKEN', 'GITHUB_RUN_ATTEMPT')}
        env.update({'GH_TOKEN': 'test-token', 'GITHUB_REPOSITORY': 'owner/repo', 'GITHUB_RUN_ID': RUN, 'PRODUCTION_BRANCH': 'claude/daily-quotes-website-lbh2wi',
                    'ARTIFACT_NAME': NAME, 'ARTIFACT_ID': AID, 'EXPECTED_SHA': SHA, 'FAKE_DIR': str(self.dir),
                    'GH_BIN': str(self.dir / 'gh'), 'SLEEP_CMD': str(self.dir / 'sleep'), 'TIMEOUT_BIN': str(self.dir / 'timeout')})
        env.update(over)
        t0 = time.time()
        p = subprocess.run(['bash', str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
        p.elapsed = time.time() - t0
        return p

    def sleeps(self):
        f = self.dir / 'sleeps'
        return f.read_text().split() if f.exists() else []

    def artifact_timeouts(self):
        """每次查 artifact 清單時，傳給 timeout 的秒數（-k 2 <秒數> gh api …）。"""
        f = self.dir / 'timeouts'
        lines = f.read_text().splitlines() if f.exists() else []
        return [int(l.split()[2]) for l in lines if '/artifacts' in l]

    def calls(self, kind):
        f = self.dir / 'calls'
        return [c for c in (f.read_text().splitlines() if f.exists() else []) if (kind in c)]


def seq(*items):
    """把回應串成 [{json/rc/err/delay}, ...]；單純的物件視為 JSON 回應。"""
    return [it if isinstance(it, dict) and ('json' in it or 'rc' in it) else {'json': it} for it in items]


def make(tmp_path, *arts, branches=None):
    e = Env()
    e.dir = tmp_path / 'fake'
    e.dir.mkdir(parents=True)
    for name, body in (('gh', FAKE_GH), ('sleep', FAKE_SLEEP), ('timeout', FAKE_TIMEOUT)):
        (e.dir / name).write_text(body)
        (e.dir / name).chmod(0o755)
    for kind, items in (('a', seq(*arts)), ('b', seq(*(branches if branches is not None else [branch()])))):
        for i, r in enumerate(items, 1):
            files = [f'{kind}_{i}', f'{kind}_last'] if i == len(items) else [f'{kind}_{i}']
            for base in files:
                for ext in ('json', 'rc', 'err', 'delay'):
                    if ext in r:
                        v = r[ext]
                        (e.dir / f'{base}.{ext}').write_text(v if isinstance(v, str) else json.dumps(v))
    return e


def test_success_when_the_artifact_goes_from_zero_zero_to_one(tmp_path):
    e = make(tmp_path, listing(), listing(), listing(art()))
    p = e.run()
    assert p.returncode == 0, p.stderr + p.stdout
    assert e.sleeps() == ['5', '5']                                                          # 0→0→1：等了兩次 5 秒就成功
    assert len(e.calls('/artifacts')) == 3 and '檢查通過' in p.stdout
    # 只查本次 run 的 artifact，而且是對正確的 repository 與目標名稱
    assert all('repos/owner/repo/actions/runs/4242/artifacts' in c and f'name={NAME}' in c for c in e.calls('/artifacts'))
    assert len(e.calls('/branches/')) == 2                                                   # 部署前與 artifact 確認後各查一次上線分支


def test_success_immediately_when_the_artifact_is_already_visible(tmp_path):
    e = make(tmp_path, listing(art()))
    p = e.run()
    assert p.returncode == 0 and e.sleeps() == []


def test_duplicate_target_name_fails_immediately_without_waiting(tmp_path):
    e = make(tmp_path, listing(art(id=1001), art(id=1002, created='2026-12-10T02:30:00Z')))
    p = e.run()
    assert p.returncode != 0 and 'duplicate' in p.stderr and '1001' in p.stderr and '1002' in p.stderr
    assert e.sleeps() == [] and len(e.calls('/artifacts')) == 1


def test_unique_name_but_wrong_id_fails(tmp_path):
    e = make(tmp_path, listing(art(id=7777)))
    p = e.run()
    assert p.returncode != 0 and 'id mismatch' in p.stderr and e.sleeps() == []


@pytest.mark.parametrize('bad,word', [(art(expired=True), 'expired'), (art(size=0), 'size'), (art(size=-5), 'size'), (art(run='999'), 'run mismatch')])
def test_expired_empty_or_foreign_artifact_fails(tmp_path, bad, word):
    p = make(tmp_path, listing(bad)).run()
    assert p.returncode != 0 and word in p.stderr


def test_never_found_fails_within_the_90_second_limit(tmp_path):
    e = make(tmp_path, listing())
    p = e.run()
    assert p.returncode != 0 and 'timeout' in p.stderr and '90' in p.stderr
    assert e.sleeps() == ['5'] * 18                                                          # 18 × 5 秒 = 90 秒上限，不會無限等待
    assert len(e.calls('/artifacts')) == 18                                                  # t=0,5,…,85 各查一次；t=90 時已用完上限，不再查詢


@pytest.mark.parametrize('rc,err', [(1, 'gh: Resource not accessible by integration (HTTP 403)'), (1, 'gh: Bad credentials (HTTP 401)'), (1, 'gh: Not Found (HTTP 404)')])
def test_permission_errors_fail_immediately_and_are_never_success(tmp_path, rc, err):
    e = make(tmp_path, {'rc': rc, 'err': err})
    p = e.run()
    assert p.returncode != 0 and 'HTTP' in p.stderr and e.sleeps() == []
    assert 'test-token' not in p.stderr + p.stdout                                           # 不洩漏 token


@pytest.mark.parametrize('raw', ['not json at all', '', '{"artifacts": "oops", "total_count": 1}', '[]', '{"total_count": 1}'])
def test_invalid_or_unexpected_json_never_counts_as_success(tmp_path, raw):
    p = make(tmp_path, {'json': raw}).run()
    assert p.returncode != 0 and ('invalid json' in p.stderr or 'unexpected' in p.stderr)


def test_more_than_one_page_is_rejected_not_guessed(tmp_path):
    body = {'total_count': 250, 'artifacts': [art()]}
    p = make(tmp_path, body).run()
    assert p.returncode != 0 and 'pagination' in p.stderr


def test_transient_api_errors_wait_then_recover_but_timeouts_never_succeed(tmp_path):
    e = make(tmp_path, {'rc': 1, 'err': 'gh: Service Unavailable (HTTP 503)'}, listing(art()))
    p = e.run()
    assert p.returncode == 0 and e.sleeps() == ['5']                                         # 5xx 暫時性錯誤：有限度等待後恢復才成功
    e2 = make(tmp_path / 'x', {'rc': 1, 'err': 'gh: Service Unavailable (HTTP 503)'})
    p2 = e2.run()
    assert p2.returncode != 0 and 'timeout' in p2.stderr and 'API' in p2.stderr             # 一直錯下去：失敗並說明原因


def test_hanging_api_calls_are_cut_off_and_total_wait_is_bounded(tmp_path):
    e = make(tmp_path, {'json': listing(art()), 'delay': '5'})
    p = e.run(API_TIMEOUT='1', MAX_WAIT='3', POLL_INTERVAL='1')
    assert p.returncode != 0 and 'timeout' in p.stderr                                       # 逾時（124）不冒充成功
    assert p.elapsed < 30                                                                    # 整體有上限


def test_other_attempts_artifacts_do_not_confuse_the_target(tmp_path):
    other = art(name='github-pages-2', id=2002)
    other2 = art(name='github-pages-3', id=3003)
    p = make(tmp_path, listing(other, art(), other2)).run()
    assert p.returncode == 0, p.stderr
    # 目標還沒出現、只有其他 attempt 的 artifact：仍然是「等待」，不是成功也不是重複
    e = make(tmp_path / 'y', listing(other, other2))
    p2 = e.run(MAX_WAIT='10')
    assert p2.returncode != 0 and 'duplicate' not in p2.stderr and 'timeout' in p2.stderr


def test_deploy_only_rerun_keeps_using_the_original_build_artifact(tmp_path):
    # 重跑第 2 次 attempt（只重跑 deploy）：build 傳來的仍是第 1 次的名稱與 ID；同 run 裡另有第 2 次 attempt 的不同名稱 artifact
    e = make(tmp_path, listing(art(name='github-pages-1', id=1001), art(name='github-pages-2', id=1002)))
    p = e.run(GITHUB_RUN_ATTEMPT='2', ARTIFACT_NAME='github-pages-1', ARTIFACT_ID='1001')
    assert p.returncode == 0, p.stderr
    # 如果錯把 ID 換成第 2 次的，就必須失敗
    e2 = make(tmp_path / 'z', listing(art(name='github-pages-1', id=1001)))
    p2 = e2.run(GITHUB_RUN_ATTEMPT='2', ARTIFACT_NAME='github-pages-1', ARTIFACT_ID='1002')
    assert p2.returncode != 0 and 'id mismatch' in p2.stderr


def test_stale_deploy_is_refused_when_production_branch_moved_on(tmp_path):
    e = make(tmp_path, listing(art()), branches=[branch(OTHER_SHA)])
    p = e.run()
    assert p.returncode != 0 and 'stale deploy' in p.stderr and OTHER_SHA in p.stderr and e.calls('/artifacts') == []   # 一開始就拒絕，不必等 artifact


def test_branch_that_moves_during_the_wait_is_refused_at_the_end(tmp_path):
    e = make(tmp_path, listing(), listing(art()), branches=[branch(SHA), branch(OTHER_SHA)])
    p = e.run()
    assert p.returncode != 0 and 'stale deploy' in p.stderr


def test_branch_lookup_failure_is_not_success(tmp_path):
    e = make(tmp_path, listing(art()), branches=[{'rc': 1, 'err': 'gh: Not Found (HTTP 404)'}])
    p = e.run()
    assert p.returncode != 0 and e.calls('/artifacts') == []


@pytest.mark.parametrize('var', ['GH_TOKEN', 'GITHUB_REPOSITORY', 'GITHUB_RUN_ID', 'PRODUCTION_BRANCH', 'ARTIFACT_NAME', 'ARTIFACT_ID', 'EXPECTED_SHA'])
def test_missing_inputs_fail_before_any_api_call(tmp_path, var):
    e = make(tmp_path, listing(art()))
    p = e.run(**{var: ''})
    assert p.returncode != 0 and var in p.stderr and not (e.dir / 'calls').exists()


@pytest.mark.parametrize('over', [{'ARTIFACT_ID': 'abc'}, {'EXPECTED_SHA': 'xyz'}, {'GITHUB_REPOSITORY': 'no-slash'}, {'GITHUB_RUN_ID': '12x'}, {'ARTIFACT_NAME': 'a b;rm'}, {'MAX_WAIT': '-1'}])
def test_malformed_inputs_are_rejected_before_any_api_call(tmp_path, over):
    e = make(tmp_path, listing(art()))
    p = e.run(**over)
    assert p.returncode != 0 and not (e.dir / 'calls').exists()


# ------------------------------------------------------------------ artifact-only 模式（PR 乾跑）
PR = {'GITHUB_EVENT_NAME': 'pull_request', 'ARTIFACT_ONLY': '1', 'EXPECTED_SHA': '', 'PRODUCTION_BRANCH': ''}


def test_artifact_only_mode_checks_the_artifact_and_never_touches_the_production_branch(tmp_path):
    e = make(tmp_path, listing(), listing(art()), branches=[branch(OTHER_SHA)])
    p = e.run(**PR)
    assert p.returncode == 0, p.stderr + p.stdout
    assert e.calls('/branches/') == [] and len(e.calls('/artifacts')) == 2                       # 完全不查上線分支（PR 的 commit 本來就不是它的 HEAD）
    assert 'artifact-only' in p.stdout


@pytest.mark.parametrize('event', ['push', 'workflow_dispatch', 'workflow_run', 'schedule', ''])
def test_artifact_only_mode_is_refused_on_every_non_pull_request_event(tmp_path, event):
    e = make(tmp_path, listing(art()))
    p = e.run(**{**PR, 'GITHUB_EVENT_NAME': event})
    assert p.returncode != 0 and 'artifact-only' in p.stderr and 'pull_request' in p.stderr
    assert not (e.dir / 'calls').exists()                                                         # 沒有任何 API 呼叫、更沒有成功


@pytest.mark.parametrize('value', ['true', '0', 'yes', '11'])
def test_only_the_exact_value_1_enables_artifact_only(tmp_path, value):
    e = make(tmp_path, listing(art()))
    p = e.run(**{**PR, 'ARTIFACT_ONLY': value})
    assert p.returncode != 0 and 'ARTIFACT_ONLY' in p.stderr and not (e.dir / 'calls').exists()


def test_production_mode_cannot_skip_the_two_head_checks(tmp_path):
    # 正式部署沒有設定 ARTIFACT_ONLY：前後各查一次上線分支；就算事件名稱剛好被設成 pull_request 也一樣
    for env in ({}, {'GITHUB_EVENT_NAME': 'push'}, {'GITHUB_EVENT_NAME': 'workflow_dispatch'}):
        e = make(tmp_path / env.get('GITHUB_EVENT_NAME', 'none'), listing(art()))
        p = e.run(**env)
        assert p.returncode == 0 and len(e.calls('/branches/')) == 2
    e2 = make(tmp_path / 'stale', listing(art()), branches=[branch(OTHER_SHA)])
    assert e2.run(GITHUB_EVENT_NAME='push').returncode != 0


def test_retention_is_checked_only_when_requested_and_must_match(tmp_path):
    seven = listing(art())                                                                        # 預設 fixture：7 天
    one = listing(art(expires='2026-12-11T02:27:52Z'))                                           # 1 天
    assert make(tmp_path / 'a', seven).run(**PR, EXPECT_RETENTION_DAYS='7').returncode == 0
    p = make(tmp_path / 'b', one).run(**PR, EXPECT_RETENTION_DAYS='7')
    assert p.returncode != 0 and 'retention mismatch' in p.stderr and '1.00' in p.stderr         # 不足 7 天：失敗並說清楚
    assert make(tmp_path / 'c', one).run(**PR).returncode == 0                                    # 沒有要求就不檢查（正式部署不會因全域保存期限設定而失敗）
    bad = listing(art(expires='garbage'))
    assert make(tmp_path / 'd', bad).run(**PR, EXPECT_RETENTION_DAYS='7').returncode != 0
    assert make(tmp_path / 'e', seven).run(**PR, EXPECT_RETENTION_DAYS='0').returncode != 0


# ------------------------------------------------------------------ 時間上限
def test_the_last_sleep_never_exceeds_the_remaining_wait(tmp_path):
    e = make(tmp_path, listing())
    p = e.run(MAX_WAIT='7', POLL_INTERVAL='5')
    assert p.returncode != 0 and 'timeout' in p.stderr
    assert e.sleeps() == ['5', '2']                                                               # 剩餘 2 秒時只睡 2 秒，不會完整睡 5 秒
    assert e.artifact_timeouts() == [7, 2]                                                        # API 逾時也不超過剩餘時間（7 秒、2 秒），不是 20 秒


def test_default_api_timeout_is_capped_by_the_remaining_wait_over_the_whole_90_seconds(tmp_path):
    e = make(tmp_path, listing())
    p = e.run()
    assert p.returncode != 0
    ts, ss = e.artifact_timeouts(), [int(x) for x in e.sleeps()]
    assert ts[0] == 20 and max(ts) <= 20 and ts[-1] == 5                                          # 一開始 20 秒，最後一次只剩 5 秒
    assert sum(ss) == 90 and max(ss) == 5                                                         # 睡眠總和正好是上限、單次不超過 5 秒
    for i, tmo in enumerate(ts):
        assert tmo <= 90 - 5 * i                                                                  # 每次查詢的逾時都不超過當時的剩餘時間


def test_head_lookups_are_separate_from_the_artifact_wait(tmp_path):
    # HEAD 查詢很慢也不會吃掉 artifact 的等待時間：睡眠次數與秒數仍然完整
    e = make(tmp_path, listing(), branches=[{'json': branch(), 'delay': '1'}])
    p = e.run(MAX_WAIT='10')
    assert p.returncode != 0 and 'timeout' in p.stderr
    assert e.sleeps() == ['5', '5']
    assert len(e.calls('/branches/')) == 1                                                        # 逾時失敗不會再做第二次 HEAD 查詢（不能在 artifact 沒確認時放行）


def test_real_elapsed_time_is_bounded_even_when_the_api_hangs_and_ignores_sigterm(tmp_path):
    e = make(tmp_path, {'json': listing(art()), 'delay': '30'})
    (e.dir / 'ignore_term').write_text('1')
    t0 = time.time()
    p = e.run(MAX_WAIT='4', POLL_INTERVAL='2', API_TIMEOUT='2', SLEEP_CMD='sleep')                # 真的 sleep，不用假的
    wall = time.time() - t0
    assert p.returncode != 0 and 'timeout' in p.stderr
    assert wall < 20, wall                                                                        # 上限 4 秒 + 最後一次 KILL 緩衝，絕不會等到 30 秒


def test_real_elapsed_time_with_real_sleep_matches_the_limit(tmp_path):
    # 腳本用 Bash 的 SECONDS 計時，它只有整數秒的精度（依 shell 啟動時間對齊），所以實際等待時間
    # 可能比 MAX_WAIT 少最多 1 秒（例如 MAX_WAIT=3 時可能是 2.1 秒就停）。因此下限是 max_wait - 1，
    # 上限仍然是 10 秒：只要真的有等待、而且不會無限等待，就符合設計。
    max_wait = 3
    e = make(tmp_path, listing())
    t0 = time.monotonic()
    p = e.run(MAX_WAIT=str(max_wait), POLL_INTERVAL='1', SLEEP_CMD='sleep')
    wall = time.monotonic() - t0
    assert p.returncode != 0, p.stdout + p.stderr
    assert 'timeout' in p.stderr, p.stderr
    assert max_wait - 1 <= wall < 10, wall                                                        # 真的有睡（不是立刻失敗），而且有上限


# ------------------------------------------------------------------ GSAT CI 的 sparse-checkout
GSAT_CI = ROOT / '.github' / 'workflows' / 'gsat-tests.yml'


def ci_sparse_entries():
    lines = GSAT_CI.read_text(encoding='utf8').splitlines()
    i = next(n for n, l in enumerate(lines) if l.strip() == 'sparse-checkout: |')
    out = []
    for l in lines[i + 1:]:
        if l.startswith(' ' * 12) and l.strip():
            out.append(l.strip())
        else:
            break
    return out


def ci_push_paths():
    lines = GSAT_CI.read_text(encoding='utf8').splitlines()
    i = next(n for n, l in enumerate(lines) if l == '  push:')
    j = next(n for n in range(i, len(lines)) if lines[n] == '    paths:')
    out = []
    for l in lines[j + 1:]:
        m = re.match(r"^      - '(.+)'$", l)
        if not m:
            break
        out.append(m.group(1))
    return out


def covered(path, entries):
    return any(path == e or path.startswith(e.rstrip('/') + '/') for e in entries)


def test_gsat_ci_checks_out_every_file_this_test_needs_instead_of_skipping():
    entries = ci_sparse_entries()
    for needed in ('.github/workflows/pages.yml', 'tools/wait_for_pages_artifact.sh', '.github/workflows/gsat-tests.yml', 'gsat/tests/test_deploy_workflow.py'):
        assert covered(needed, entries), f'GSAT CI 的 sparse-checkout 沒有 {needed}（測試會因缺檔失敗或被略過）'
    assert 'gsat' in entries and 'tools/stage_site.sh' in entries                                  # 原有項目還在


def test_gsat_ci_runs_again_when_only_the_deploy_workflow_or_script_changes_after_merge():
    paths = ci_push_paths()
    for must in ('.github/workflows/pages.yml', 'tools/wait_for_pages_artifact.sh', '.github/workflows/gsat-tests.yml', 'gsat/**'):
        assert must in paths, must


def test_gsat_ci_settings_that_must_not_change_are_unchanged():
    c = GSAT_CI.read_text(encoding='utf8')
    assert 'container: mcr.microsoft.com/playwright/python:v1.63.0-noble' in c
    assert "GSAT_REQUIRE_WEBKIT: '1'" in c
    assert 'run: python3 -m pytest gsat/tests -q -rs -p no:cacheprovider --junitxml=/tmp/gsat-junit.xml' in c
    assert 'sparse-checkout-cone-mode: false' in c


def test_simulated_sparse_checkout_contains_everything_the_deployment_tests_read(tmp_path):
    """把 CI 的 sparse 清單套在 repo 上（只複製清單內的路徑），這些檔案都必須在。"""
    entries = ci_sparse_entries()
    for needed in ('.github/workflows/pages.yml', 'tools/wait_for_pages_artifact.sh', '.github/workflows/gsat-tests.yml', 'gsat/tests/test_deploy_workflow.py'):
        src = ROOT / needed
        assert src.is_file() and covered(needed, entries)
        dst = tmp_path / needed
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(src, dst)
    assert (tmp_path / 'tools' / 'wait_for_pages_artifact.sh').is_file()
