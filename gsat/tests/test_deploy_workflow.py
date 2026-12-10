"""部署流程（.github/workflows/pages.yml 與 tools/wait_for_pages_artifact.sh）的測試。

不需要瀏覽器、不連網：workflow 用文字結構檢查（CI 映像沒有 YAML 套件，所以只看縮排與固定字串），
檢查腳本用假的 gh 與假的 sleep 驅動，驗證它在各種 API 回應下「只在確實正確時才成功」。"""
import json
import os
import pathlib
import re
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
    return lines[start:end]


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
    assert 'secrets.' not in t                                                               # 不新增 secrets
    uses = sorted(re.findall(r'uses: (\S+)', t))
    assert uses == sorted(['actions/checkout@v4', 'actions/checkout@v4', 'actions/configure-pages@v5', 'actions/upload-pages-artifact@v3', 'actions/deploy-pages@v4'])   # 版本不變、只用官方 actions


def test_build_and_deploy_are_separate_jobs_and_deploy_needs_build():
    jobs = re.findall(r'^  ([A-Za-z_-]+):\s*$', text().split('\njobs:\n')[1], re.M)
    assert jobs == ['build', 'deploy']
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
    b = job_text('build')
    assert 'pages: write' not in b and 'id-token' not in b and 'actions:' not in b


def test_production_and_pr_dry_run_concurrency_are_isolated():
    t = text()
    m = re.search(r"^concurrency:\n  group: (.+)\n  cancel-in-progress: true$", t, re.M)
    assert m, 'concurrency 必須保留 cancel-in-progress: true'
    expr = m.group(1)
    # 正式部署（push／workflow_run／workflow_dispatch）的 group 就是 pages；只有 pull_request 才換成自己的 group
    assert expr == "${{ github.event_name == 'pull_request' && format('pages-pr-{0}', github.event.pull_request.number) || 'pages' }}"
    pr_group = 'pages-pr-7'
    assert pr_group != 'pages' and pr_group.startswith('pages-pr-')


def test_pull_request_dry_run_never_deploys_and_covers_the_three_files():
    t = text()
    m = re.search(r"^  pull_request:\n    branches: \[claude/daily-quotes-website-lbh2wi\]\n    paths:\n((?:      - '.+'\n)+)", t, re.M)
    assert m
    assert re.findall(r"'(.+)'", m.group(1)) == ['.github/workflows/pages.yml', 'tools/wait_for_pages_artifact.sh', 'gsat/tests/test_deploy_workflow.py']
    assert re.search(r"^    if: github.event_name != 'pull_request'$", job_text('deploy'), re.M)   # PR 事件跳過 deploy，不會建立 github-pages deployment
    assert 'if:' not in job_text('build')                                                          # build 在 PR 乾跑也要實際跑
    assert 'environment:' not in job_text('build')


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
def art(name=NAME, id=AID, size=2048, expired=False, run=RUN, created='2026-12-10T02:27:58Z'):
    return {'id': int(id), 'name': name, 'size_in_bytes': size, 'expired': expired, 'created_at': created,
            'expires_at': '2026-12-17T02:27:52Z', 'workflow_run': {'id': int(run)}}


def listing(*arts):
    return {'total_count': len(arts), 'artifacts': list(arts)}


def branch(sha=SHA):
    return {'name': 'claude/daily-quotes-website-lbh2wi', 'commit': {'sha': sha}}


FAKE_GH = r'''#!/bin/sh
D="$FAKE_DIR"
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


class Env:
    """一個假的 GitHub：artifacts／branches 各給一串回應（最後一個會一直重複）。用 make() 建立。"""

    def run(self, **over):
        env = {k: v for k, v in os.environ.items() if k not in ('GH_TOKEN', 'GITHUB_RUN_ATTEMPT')}
        env.update({'GH_TOKEN': 'test-token', 'GITHUB_REPOSITORY': 'owner/repo', 'GITHUB_RUN_ID': RUN, 'PRODUCTION_BRANCH': 'claude/daily-quotes-website-lbh2wi',
                    'ARTIFACT_NAME': NAME, 'ARTIFACT_ID': AID, 'EXPECTED_SHA': SHA, 'FAKE_DIR': str(self.dir),
                    'GH_BIN': str(self.dir / 'gh'), 'SLEEP_CMD': str(self.dir / 'sleep')})
        env.update(over)
        t0 = time.time()
        p = subprocess.run(['bash', str(SCRIPT)], env=env, capture_output=True, text=True, timeout=60)
        p.elapsed = time.time() - t0
        return p

    def sleeps(self):
        f = self.dir / 'sleeps'
        return f.read_text().split() if f.exists() else []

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
    for name, body in (('gh', FAKE_GH), ('sleep', FAKE_SLEEP)):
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
    assert len(e.calls('/artifacts')) == 19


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
