"""第二批（Lo 2026-12-26 核准方案 2）：30 天路線付費題目改由伺服器保護。

146 題重測保留題與 20 篇付費閱讀題只在私有 plan.json（tools/split_plan.py），公開頁是佔位；付費帳號經 paid-content 下載後合併。
測試用 conftest.STUB 的假伺服器（paid-content：沒登入 401、沒付費 403、檔案不在 404），plan.json 內容是依佔位產生的測試題目，
不是正式題目。有 private/plan.json 的工作目錄另驗正式題目的拆分與還原（CI 沒有私有檔時略過）。
驗收表編號（第二批規劃文件）標在每個測試的說明裡。
"""
import json
import re
from datetime import datetime, timedelta, timezone

import pytest

from conftest import ROOT, STUB, TEST_PAGE

PAGE = ROOT / 'index.html'
PRIV_PLAN = ROOT / 'private' / 'plan.json'
PH = '\u0000plan-row-'


def _arr(s, name):
    return json.loads(re.search(r'const %s=(\[.*?\]);\n' % name, s, re.S).group(1))


def _syn_plan():
    """依公開頁的佔位產生測試用 plan.json（題號、分類、難度、技巧與佔位一致）。"""
    s = PAGE.read_text(encoding='utf-8')
    raw, rb = _arr(s, 'RAW'), _arr(s, 'RBANK')
    rows = {str(i): [r[0], 'Reserved item %d takes the ___ option.' % i, ['right%d' % i, 'x%da' % i, 'x%db' % i, 'x%dc' % i], 0,
                     None, '測試詳解', r[6], '測試中譯', None, None, None, None, 1]
            for i, r in enumerate(raw) if isinstance(r[1], str) and r[1].startswith(PH)}
    reading = {str(i): {'skill': r['skill'], 'passages': [{'heading': 'Notice', 'body': 'Test passage %d.' % i, 'translation': '測試'}],
                        'q': 'Test question %d?' % i, 'o': ['A', 'B', 'C', 'D'], 'a': 0, 'explain': '測試詳解', 'ev': []}
               for i, r in enumerate(rb) if r.get('locked') == 1}
    return {'v': 1, 'rows': rows, 'reading': reading}


SYN = json.dumps(_syn_plan(), ensure_ascii=False)


def _iso(days=0, seconds=0):
    return (datetime.now(timezone.utc) + timedelta(days=days, seconds=seconds)).isoformat()


@pytest.fixture
def opn(browser):
    made = []

    def _open(sbk=None, ctx=None, init=None):
        c = ctx or browser.new_context(viewport={'width': 390, 'height': 844})
        if not ctx:
            made.append(c)
            c.add_init_script('window.__SBK=%s;' % json.dumps(sbk if sbk is not None else {}))
            if init:
                c.add_init_script(init)
            c.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB))
        p = c.new_page()
        dl = []
        p.on('console', lambda m: m.text.startswith('__dl:paid-content/plan.json') and dl.append(1))
        p.errors = []
        p.on('pageerror', lambda e: p.errors.append(str(e)))
        p.dl = dl
        p.goto(TEST_PAGE.as_uri())
        p.wait_for_function('window.__t&&window.__t.S')
        p.wait_for_timeout(400)
        return p
    yield _open
    for c in made:
        c.close()


def st(p):
    return p.evaluate("""()=>{const t=__t;return {plan:t.paidPlanState(),paid:!!t.S.paid,tb:t.TBANK.length,
      rb:t.RBANK.filter(t.rbOk).length,rbIds:t.RBANK.filter(t.rbOk).map(r=>r.id),cov:t.coveredDays()}}""")


def paid_sbk(**k):
    d = {'paid': True, 'files': {'plan.json': SYN}, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _iso(days=60)}}
    d.update(k)
    return d


def plan_day(p):
    """建立診斷結果，讓計畫頁與 Day 14 可以開始（直接設定，不影響付費題目狀態）。"""
    p.evaluate("""()=>{const t=__t,S=t.S;const qs=t.PBANK.filter((q,i)=>i%15===0).slice(0,30);
      S.diag={qs:qs,ans:qs.map(q=>(q.a+1)%4),times:qs.map(()=>20),unsure:[],level:2};S.res=t.analyze(S.diag);S.res.at=1;
      S.planOrder=S.res.ranked.map(x=>x.t);S.first={mix:qs.map(q=>[q.tag,q.lv])};S.daysDone={};for(let d=1;d<14;d++)S.daysDone[d]=true;S.seen={}}""")


# ---------- 公開頁本身 ----------

def test_public_page_has_placeholders_only():
    """驗收 2、4：公開頁 146 題保留題、20 篇付費閱讀題都是佔位；佔位保留題號、分類、難度、技巧；每種技巧公開 4 篇。"""
    s = PAGE.read_text(encoding='utf-8')
    raw, rb = _arr(s, 'RAW'), _arr(s, 'RBANK')
    ph = [i for i, r in enumerate(raw) if isinstance(r[1], str) and r[1].startswith(PH)]
    assert len(ph) == 146 and all(raw[i][1] == PH + str(i) and raw[i][2] == [] and raw[i][12] == 1 for i in ph)
    assert not [i for i, r in enumerate(raw) if len(r) > 12 and r[12] == 1 and r[2]], '公開頁不得有任何保留題內容'
    locked = [i for i, r in enumerate(rb) if r.get('locked') == 1]
    assert locked == list(range(20, 40)) and all(set(rb[i]) == {'skill', 'locked'} for i in locked)
    free = {}
    for r in rb[:20]:
        assert r.get('passages') and r.get('o')
        free[r['skill']] = free.get(r['skill'], 0) + 1
    assert free == {'purpose': 4, 'detail': 4, 'infer': 4, 'vocab': 4, 'cross': 4}
    assert "PLAN_PRIVATE_FILE='plan.json'" in s and 'paid-content?f=' in s


@pytest.mark.skipif(not PRIV_PLAN.exists(), reason='沒有 private/plan.json（正式題目不在公開儲存庫）')
def test_real_plan_merges_back_to_identical_bank():
    """驗收 4：正式 plan.json 合併回公開頁後，題庫與閱讀題庫和拆分前逐筆相同；公開頁不含任何私有題目文字。"""
    s = PAGE.read_text(encoding='utf-8')
    d = json.loads(PRIV_PLAN.read_text(encoding='utf-8'))
    raw, rb = _arr(s, 'RAW'), _arr(s, 'RBANK')
    assert len(d['rows']) == 146 and len(d['reading']) == 20
    for k, r in d['rows'].items():
        assert raw[int(k)][0] == r[0] and raw[int(k)][6] == r[6] and json.dumps(r[1], ensure_ascii=False)[1:-1] not in s
    for k, r in d['reading'].items():
        assert rb[int(k)]['skill'] == r['skill'] and json.dumps(r['q'], ensure_ascii=False)[1:-1] not in s


# ---------- 未登入、未付費、免費流程 ----------

def test_guest_and_free_member_never_get_plan_and_free_flow_unchanged(opn):
    """驗收 1、5、6：未登入與登入未付費都拿不到付費題目（伺服器 401／403，網頁不合併）；Day 1–7 照常、Day 8 起鎖住。"""
    for sbk in ({'user': None, 'files': {'plan.json': SYN}}, {'paid': False, 'files': {'plan.json': SYN}}):
        p = opn(sbk)
        s = st(p)
        assert s['tb'] == 0 and s['rb'] == 20 and s['rbIds'] == list(range(20)) and not s['paid'] and s['cov'] == 7
        assert s['plan'] == '' and not p.dl, '未付費不應下載 plan.json'
        plan_day(p)
        p.evaluate("()=>{__t.S.daysDone={};__t.startPlanDay(1,true)}")
        assert p.evaluate("()=>!!__t.getR()&&__t.getR().list.length>0"), 'Day 1 照常開始'
        p.evaluate("()=>__t.setR(null)")
        p.evaluate("()=>__t.startPlanDay(8,true)")
        assert p.evaluate("()=>!__t.getR()")
        assert not p.errors


def test_free_reading_drill_uses_public_20_three_each_unseen_first(opn):
    """驗收 18：免費閱讀補強只出公開 20 篇；每次 3 題；先出沒做過的文章。"""
    p = opn({'paid': False})
    out = p.evaluate("""()=>{const t=__t,S=t.S;S.readSeen={};const res={};
      ['purpose','detail','infer','vocab','cross'].forEach(k=>{const a=t.pickReadingFor(k,3).map(q=>q.id);
        a.forEach(id=>S.readSeen[id]=true);const b=t.pickReadingFor(k,3).map(q=>q.id);res[k]=[a,b]});return res}""")
    for k, (a, b) in out.items():
        assert len(a) == 3 and len(b) == 3 and all(i < 20 for i in a + b), (k, a, b)
        unseen = [i for i in b if i not in a]
        assert len(unseen) == 1 and b[0] == unseen[0], '先出唯一沒做過的那篇'


# ---------- 付費會員 ----------

def test_paid_member_loads_plan_and_banks_update(opn):
    """驗收 10、11：期間制有效會員下載 plan.json 後，TBANK 為 146 題、可用閱讀題 40 篇，題號不變；閱讀日可用付費 20 篇。"""
    p = opn(paid_sbk())
    p.wait_for_function("__t.paidPlanState()==='ok'")
    s = st(p)
    assert s['paid'] and s['tb'] == 146 and s['rb'] == 40 and s['rbIds'] == list(range(40)) and s['cov'] == 30
    ids = p.evaluate("()=>__t.TBANK.map(q=>q.id)")
    assert sorted(ids) == sorted(int(k) for k in json.loads(SYN)['rows']) and len(set(ids)) == 146
    assert p.evaluate("()=>__t.TBANK.every(q=>__t.BANK[q.id]===q&&q.q==='Reserved item '+q.id+' takes the ___ option.')")
    eight = p.evaluate("()=>__t.pickReadingFor('detail',8).map(q=>q.id)")
    assert len(set(eight)) == 8 and any(i >= 20 for i in eight)
    assert not p.errors


def test_permanent_member_loads_plan(opn):
    """驗收 12：永久會員照常取得付費題目（伺服器 200），所有付費功能與修改前相同。"""
    p = opn(paid_sbk(paidRow={'email': 'a@b.c', 'permanent': True, 'ends_at': None}))
    p.wait_for_function("__t.paidPlanState()==='ok'")
    s = st(p)
    assert s['paid'] and s['tb'] == 146 and s['rb'] == 40 and s['cov'] == 30
    assert p.evaluate("()=>__t.paidUntilV()") == 0


def test_day14_retest_only_after_private_bank_loaded_and_uses_reserved(opn):
    """驗收 6、11：Day 14 重測要私有題庫載入成功才開始，並優先只抽保留題。"""
    p = opn(paid_sbk())
    p.wait_for_function("__t.paidPlanState()==='ok'")
    plan_day(p)
    p.evaluate("()=>__t.startPlanDay(14,true)")
    r = p.evaluate("""()=>{const R=__t.getR(),t=__t;const rs=R.list.filter(q=>t.BANK[q.id].rs).length;
      const avail=t.S.first.mix.filter(([g,lv])=>t.TBANK.some(q=>q.tag===g&&q.lv===lv)).length;return {n:R.list.length,rs:rs,avail:avail,mode:R.mode}}""")
    assert r['mode'] == 'diag' and r['rs'] > 0 and r['rs'] <= r['avail']


def test_private_bank_unavailable_day14_waits_and_never_falls_back(opn):
    """驗收 13：私有題庫讀不到（檔案不在、伺服器錯誤）時，Day 14 不開始、顯示重試，不改用練習題；重試成功後才開始。"""
    p = opn(paid_sbk(files={}))
    p.wait_for_function("__t.paidPlanState()==='fail'")
    plan_day(p)
    p.evaluate("()=>__t.startPlanDay(14,true)")
    p.wait_for_selector('#planWait [data-act="planRetry"]')
    assert p.evaluate("()=>!__t.getR()") and st(p)['tb'] == 0
    assert '不會改用練習題' in p.inner_text('#planWaitMsg')
    p.evaluate("o=>{window.__SBK.files={'plan.json':o}}", SYN)
    p.click('#planWait [data-act="planRetry"]')
    p.wait_for_function("!!__t.getR()&&__t.getR().mode==='diag'")
    assert st(p)['tb'] == 146


def test_expired_member_locked_and_no_plan(opn):
    """驗收 7：期間制已到期：網頁 Day 8–30 鎖住，付費題目清除（伺服器端 403 另見 supabase/tests/paid.test.mjs）。"""
    p = opn(paid_sbk(paidRow={'email': 'a@b.c', 'permanent': False, 'ends_at': _iso(days=-1)}))
    p.wait_for_timeout(500)
    s = st(p)
    assert not s['paid'] and s['tb'] == 0 and s['rb'] == 20 and s['cov'] == 7 and s['plan'] == ''


def test_refund_revokes_on_recheck_when_tab_returns(opn):
    """驗收 8、15：退款（伺服器改為未付費）後，回到前景或重新取得焦點時重新確認：撤銷付費狀態、清除已載入的付費題目。"""
    p = opn(paid_sbk())
    p.wait_for_function("__t.paidPlanState()==='ok'")
    p.evaluate("()=>{window.__SBK.paid=false}")
    p.wait_for_timeout(15500)   # 重新確認的最短間隔 15 秒
    p.evaluate("()=>document.dispatchEvent(new Event('visibilitychange'))")
    p.wait_for_function("!__t.S.paid&&__t.paidPlanState()===''")
    s = st(p)
    assert s['tb'] == 0 and s['rb'] == 20 and s['cov'] == 7


def test_logout_and_account_switch_clear_paid_content(opn):
    """驗收 9：登出、切換到免費帳號：已載入的付費內容清除，保留題回到 0 題、閱讀題回到 20 篇。"""
    p = opn(paid_sbk())
    p.wait_for_function("__t.paidPlanState()==='ok'")
    p.evaluate("()=>window.__sbEmit('SIGNED_OUT',null)")
    p.wait_for_function("__t.paidPlanState()===''")
    s = st(p)
    assert s['tb'] == 0 and s['rb'] == 20 and not s['paid']
    q = opn(paid_sbk(paidUsers=['1']))
    q.wait_for_function("__t.paidPlanState()==='ok'")
    q.evaluate("()=>{window.__SBK.user={email:'free@b.c',id:'2'};window.__sbEmit('SIGNED_IN',{user:{email:'free@b.c',id:'2'}})}")
    q.wait_for_function("__t.paidPlanState()===''&&!__t.S.paid")
    assert st(q)['tb'] == 0 and st(q)['rb'] == 20


def test_logout_during_download_never_merges_into_new_account(opn):
    """驗收 20：付費內容下載途中登出或切換帳號，原帳號尚未完成的下載不得載入新的免費帳號。"""
    slow = ("(function(){const f0=window.fetch;window.fetch=function(u,o){if(String(u).indexOf('paid-content?f=plan.json')>=0)"
            "return new Promise(ok=>setTimeout(()=>ok(f0(u,o)),1500));return f0(u,o)}})();")
    for ev in ("window.__sbEmit('SIGNED_OUT',null)",
               "window.__SBK.user={email:'free@b.c',id:'2'};window.__SBK.paidUsers=['1'];window.__sbEmit('SIGNED_IN',{user:{email:'free@b.c',id:'2'}})"):
        p = opn(paid_sbk(paidRow={'email': 'a@b.c', 'permanent': True, 'ends_at': None}, files={}))
        p.wait_for_function("__t.paidPlanState()==='fail'")
        p.evaluate(slow)
        p.evaluate("o=>{window.__SBK.files={'plan.json':o};__t.clearPaidPlan();__t.loadPaidPlan()}", SYN)
        assert p.evaluate("__t.paidPlanState()") == 'loading'
        p.evaluate("()=>{%s}" % ev)
        p.wait_for_timeout(2500)
        s = st(p)
        assert s['tb'] == 0 and s['rb'] == 20 and s['plan'] in ('', 'fail') and not s['paid'], s


def test_tab_left_open_past_expiry_locks_automatically(opn):
    """驗收 14：分頁一直開著跨過到期時間：到期時自動鎖回、清除付費題目（不需重新載入）。"""
    p = opn(paid_sbk(paidRow={'email': 'a@b.c', 'permanent': False, 'ends_at': _iso(seconds=6)}))
    p.wait_for_function("__t.paidPlanState()==='ok'")
    assert st(p)['cov'] == 30
    p.evaluate("()=>{window.__SBK.paid=false}")   # 到期後伺服器不再回傳資格
    p.wait_for_function("!__t.S.paid&&__t.paidPlanState()===''", timeout=12000)
    s = st(p)
    assert s['tb'] == 0 and s['cov'] == 7


def test_other_tab_logout_syncs(opn, browser):
    """驗收 21：另一個分頁登出（登入資料被刪除）後，這個分頁同步登出並清除付費內容。"""
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.add_init_script('window.__SBK=%s;' % json.dumps(paid_sbk(paidRow={'email': 'a@b.c', 'permanent': True, 'ends_at': None})))
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB))
    try:
        a, b = opn(ctx=ctx), opn(ctx=ctx)
        b.wait_for_function("__t.paidPlanState()==='ok'")
        b.evaluate("()=>{window.__SBK.user=null}")             # 共用的登入資料：另一分頁登出後，這個分頁讀到的也是未登入
        a.evaluate("()=>{const k=Object.keys(localStorage).find(k=>/^sb-.*-auth-token$/.test(k));localStorage.removeItem(k)}")
        b.wait_for_function("__t.paidPlanState()===''&&!__t.S.paid", timeout=5000)
        assert st(b)['tb'] == 0
    finally:
        ctx.close()


def test_repeated_loads_never_duplicate_and_keep_records(opn):
    """驗收 22、17：多次登入、重新確認、網路恢復與重複下載後，TBANK 維持 146 題、閱讀題 40 篇，不重複加入；學習紀錄不變。"""
    p = opn(paid_sbk(paidRow={'email': 'a@b.c', 'permanent': True, 'ends_at': None}))
    p.wait_for_function("__t.paidPlanState()==='ok'")
    p.evaluate("()=>{__t.S.readSeen={3:true,25:false};__t.S.seen={397:1}}")
    for _ in range(3):
        p.evaluate("o=>{__t.mergePaidPlan(JSON.parse(o));__t.loadPaidPlan();window.dispatchEvent(new Event('online'))}", SYN)
        p.evaluate("()=>__t.fetchPaid()")
        p.wait_for_timeout(300)
    p.evaluate("()=>{__t.clearPaidPlan();return __t.loadPaidPlan()}")
    p.wait_for_function("__t.paidPlanState()==='ok'")
    s = st(p)
    assert s['tb'] == 146 and s['rb'] == 40
    assert p.evaluate("()=>new Set(__t.TBANK.map(q=>q.id)).size===__t.TBANK.length&&__t.BANK.length===678&&__t.RBANK.length===40")
    assert p.evaluate("()=>JSON.stringify(__t.S.readSeen)") == '{"3":true,"25":false}' and p.evaluate("()=>__t.S.seen[397]") == 1
    assert not p.errors


def test_old_records_with_private_ids_still_load(opn):
    """驗收 17：修改前存的本機紀錄（含付費閱讀題 25 答錯、保留題 397 做過與答錯）在免費狀態照常載入、錯題回顧不出錯；
    付費題目載入後，同一份紀錄接上（閱讀題 25 回到錯題回顧），紀錄本身完全不變。"""
    blob = {'savedAt': 1, 'diag': None, 'res': None, 'extra': {'397': False}, 'dayDone': True, 'daysDone': {'1': True},
            'readSeen': {'2': True, '25': False}, 'seen': {'397': 5}}
    init = "localStorage.setItem('scoreRescue.v2',%s);" % json.dumps(json.dumps(blob))
    p = opn({'paid': False}, init=init)
    plan_day(p)
    p.evaluate("()=>{__t.S.readSeen={2:true,25:false};__t.S.seen={397:5};__t.S.extra={397:false}}")
    free = p.evaluate("()=>__t.wrongReviewList(200).map(q=>q.passages?'r'+q.id:q.id)")
    assert 'r25' not in free and 397 not in free and all(isinstance(x, int) or x.startswith('r') for x in free)
    p.evaluate("o=>{__t.mergePaidPlan(JSON.parse(o))}", SYN)
    paid = p.evaluate("()=>__t.wrongReviewList(200).map(q=>q.passages?'r'+q.id:q.id)")
    assert 'r25' in paid
    assert p.evaluate("()=>JSON.stringify([__t.S.readSeen,__t.S.seen,__t.S.extra])") == '[{"2":true,"25":false},{"397":5},{"397":false}]'
    assert not p.errors
