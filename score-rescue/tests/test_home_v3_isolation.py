"""首頁 v3：詞性前測成績的帳號隔離與訪客隔離（12/28 Lo 指示二-1、二-5）。
- 成績依帳號存：sr_pos_pre.u.帳號 id；訪客 sr_pos_pre.g。首頁只讀目前紀錄主人的那一份。
- A→B→A、登出、訪客登入、登入連結換帳號、多分頁都不得跨帳號顯示成績或弱點；訪客成績不自動算到帳號。
- 沒有前測紀錄的舊使用者：不推定沒做過、不改動任何既有學習紀錄。"""
import json

from conftest import ROOT, SB_TOKEN_KEY
from test_isolation_member_ui import login, logout, mark, A, B, KEY  # noqa: F401
from test_phase4_fixes import opn  # noqa: F401  （opn 是 fixture：設定放 localStorage __cfg，可用登入連結網址開新分頁）
from test_pos import open_pos, answer  # noqa: F401


def put(p, owner, total, weak):
    key = 'sr_pos_pre.g' if owner is None else 'sr_pos_pre.u.' + owner
    p.evaluate("([k,v])=>localStorage.setItem(k,JSON.stringify(v))",
               [key, {'owner': owner or 'guest', 'at': 1, 'total': total, 'n': 15, 'weak': weak}])


def home(p):
    p.evaluate("()=>__t.go('home')")
    return p.evaluate("()=>({st:document.querySelector('#homeNext').dataset.state,t:document.querySelector('#homeNext').textContent})")


def test_account_a_b_a(opn):
    p = opn({'user': A})
    put(p, '1', 9, '形容詞修飾名詞')
    h = home(p)
    assert h['st'] == 'posDone' and '9 / 15' in h['t'] and '形容詞修飾名詞' in h['t']
    login(p, B)
    h = home(p)
    assert h['st'] == 'new' and '9 / 15' not in h['t'] and '形容詞修飾名詞' not in h['t']
    put(p, '2', 12, '名詞')
    h = home(p)
    assert '12 / 15' in h['t'] and '9 / 15' not in h['t']
    login(p, A)
    h = home(p)
    assert '9 / 15' in h['t'] and '12 / 15' not in h['t'] and '名詞」' not in h['t'].replace('形容詞修飾名詞」', '')


def test_logout_shows_only_guest_record(opn):
    p = opn({'user': A})
    put(p, '1', 9, '形容詞修飾名詞')
    put(p, None, 3, '主要動詞')
    assert '9 / 15' in home(p)['t']
    logout(p)
    h = home(p)
    assert '3 / 15' in h['t'] and '9 / 15' not in h['t']


def test_guest_record_not_attributed_after_login(opn):
    p = opn({'user': None})
    put(p, None, 3, '主要動詞')
    assert '3 / 15' in home(p)['t']
    login(p, A)
    h = home(p)
    assert h['st'] == 'new' and '3 / 15' not in h['t']
    assert p.evaluate("()=>localStorage.getItem('sr_pos_pre.u.1')") is None, '訪客成績不會寫成帳號的'
    assert json.loads(p.evaluate("()=>localStorage.getItem('sr_pos_pre.g')"))['total'] == 3, '訪客成績保留'


def test_record_with_wrong_owner_is_ignored(opn):
    p = opn({'user': A})
    p.evaluate("()=>localStorage.setItem('sr_pos_pre.u.1',JSON.stringify({owner:'2',at:1,total:9,n:15,weak:'x'}))")
    p.evaluate("()=>localStorage.setItem('sr_pos_pre',JSON.stringify({at:1,total:9,n:15,weak:'x'}))")   # 舊的共用鍵不讀
    assert home(p)['st'] == 'new'


def test_login_link_switch_never_shows_previous_score(opn):
    a = opn({'user': A})
    put(a, '1', 9, '形容詞修飾名詞')
    assert '9 / 15' in home(a)['t']
    a.evaluate("c=>localStorage.setItem('__cfg',JSON.stringify(c))", {'user': B, 'sessDelay': 1500})
    b = opn(ctx=a.context, hash_='#access_token=x&type=magiclink', wait=0)
    b.wait_for_function('window.__t&&window.__t.S')
    b.wait_for_timeout(300)
    early = b.evaluate("()=>document.querySelector('#view-home').textContent")
    assert '9 / 15' not in early and '形容詞修飾名詞」' not in early, '確認前不顯示 A 的成績'
    b.wait_for_timeout(1800)
    h = home(b)
    assert b.evaluate('__t.storeKey()') == KEY + '.u.2' and h['st'] == 'new' and '9 / 15' not in h['t']


def test_other_tab_finishing_pretest_updates_home(opn):
    a = opn({'user': A})
    b = opn(ctx=a.context)
    assert home(b)['st'] == 'new'
    put(a, '1', 11, '副詞修飾動詞')
    b.wait_for_function("document.querySelector('#homeNext').dataset.state==='posDone'", timeout=5000)
    assert '11 / 15' in b.inner_text('#homeNext')
    put(a, '2', 5, '名詞')                                      # 別的帳號的成績變動，不影響這個分頁
    b.wait_for_timeout(300)
    assert '5 / 15' not in b.inner_text('#homeNext')


def test_pos_page_saves_under_current_account_and_guest(open_pos):
    p = open_pos()
    p.evaluate("([k,u])=>localStorage.setItem(k,JSON.stringify({user:u}))", [SB_TOKEN_KEY, A])
    p.click('#go')
    for a in p.evaluate('__pos.PRE.map(q=>q.a)'):
        answer(p, a)
    rec = json.loads(p.evaluate("()=>localStorage.getItem('sr_pos_pre.u.1')"))
    assert rec['owner'] == '1' and rec['total'] == 15 and rec['n'] == 15
    assert p.evaluate("()=>localStorage.getItem('sr_pos_pre.g')") is None
    g = open_pos()
    g.click('#go')
    for a in g.evaluate('__pos.PRE.map(q=>q.a)'):
        answer(g, (a + 1) % 4)
    rec = json.loads(g.evaluate("()=>localStorage.getItem('sr_pos_pre.g')"))
    assert rec['owner'] == 'guest' and rec['total'] == 0


def test_legacy_user_without_pretest_record_keeps_progress(opn):
    """舊使用者沒有前測紀錄：不顯示「尚未做過」，學習紀錄（診斷、天數）照常顯示，走完各分頁也不改動既有紀錄。"""
    p = opn({'user': A})
    mark(p, [1, 2, 3])
    before = p.evaluate("k=>localStorage.getItem(k)", KEY + '.u.1')
    h = home(p)
    assert h['st'] == 'freeMid' and '已完成 3 / 30 天' in h['t']
    for tab in ('practice', 'exams', 'mine', 'home'):
        p.click('#tabbar [data-tab="%s"]' % tab)
    txt = p.inner_text('#practiceBody') if p.is_visible('#practiceBody') else p.evaluate("()=>document.querySelector('#practiceBody').textContent")
    assert '尚未' not in txt and '沒做過' not in txt
    after = json.loads(p.evaluate("k=>localStorage.getItem(k)", KEY + '.u.1'))
    assert sorted(map(int, after['daysDone'])) == [1, 2, 3]
    assert json.loads(before)['res'] == after['res']


def test_source_has_no_shared_pretest_key():
    s = (ROOT / 'pos' / 'index.html').read_text(encoding='utf-8')
    assert "setItem('sr_pos_pre'," not in s
    assert "'sr_pos_pre.u.'+own:'sr_pos_pre.g'" in s


# ---------- 12/28 Lo 指示三：前測作答途中身分改變，不把成績寫進另一個帳號或訪客紀錄 ----------
def _pos_ctx(browser):
    from conftest import STUB, http_url
    from test_isolation_member_ui import STUB2
    from test_pos import POS_STUB
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript',
                                                       body=POS_STUB if '/pos/' in (r.request.frame.url if r.request.frame else '') else STUB2))
    return ctx, http_url


def _start_pos(ctx, http_url):
    p = ctx.new_page()
    p.goto(http_url(ROOT / 'pos' / 'index.html'))
    p.wait_for_function('window.__pos')
    p.click('#go')
    return p


def _finish_pos(p):
    for a in p.evaluate('__pos.PRE.slice(__pos.st.pre.i).map(q=>q.a)'):
        answer(p, a)
    p.wait_for_selector('#scoreNum')


def _set_token(ctx, http_url, user):
    """另一個分頁登入或登出：寫入（或刪除）登入資料，等這個分頁讀得到。"""
    q = ctx.new_page()
    q.goto(http_url(ROOT / 'privacy.html'))
    if user:
        q.evaluate("([k,u])=>localStorage.setItem(k,JSON.stringify({user:u}))", [SB_TOKEN_KEY, user])
    else:
        q.evaluate("k=>localStorage.removeItem(k)", SB_TOKEN_KEY)
    q.close()


def _wait_token(p, uid):
    p.wait_for_function("([k,u])=>{const t=JSON.parse(localStorage.getItem(k)||'null');return ((t&&t.user&&t.user.id)||null)===u}",
                        arg=[SB_TOKEN_KEY, uid], timeout=10000)


def _records(p):
    return p.evaluate("()=>Object.keys(localStorage).filter(k=>k.indexOf('sr_pos_pre')===0).sort()")


def test_pretest_saved_under_same_account_when_identity_unchanged(browser):
    ctx, http_url = _pos_ctx(browser)
    try:
        _set_token(ctx, http_url, A)
        p = _start_pos(ctx, http_url)
        _finish_pos(p)
        assert _records(p) == ['sr_pos_pre.u.1'] and p.locator('#idChangedNote').count() == 0
    finally:
        ctx.close()


def test_pretest_a_then_other_tab_logs_in_b(browser):
    ctx, http_url = _pos_ctx(browser)
    try:
        _set_token(ctx, http_url, A)
        p = _start_pos(ctx, http_url)
        answer(p, p.evaluate('__pos.PRE[0].a'))
        _set_token(ctx, http_url, B)
        _wait_token(p, '2')
        _finish_pos(p)
        assert _records(p) == [], 'A 的成績不寫進 B、A 或訪客'
        assert p.is_visible('#idChangedNote')
    finally:
        ctx.close()


def test_pretest_guest_then_logs_in(browser):
    ctx, http_url = _pos_ctx(browser)
    try:
        p = _start_pos(ctx, http_url)
        answer(p, p.evaluate('__pos.PRE[0].a'))
        _set_token(ctx, http_url, A)
        _wait_token(p, '1')
        _finish_pos(p)
        assert _records(p) == [], '訪客開始的成績不寫進帳號，也不寫成訪客紀錄'
        assert p.is_visible('#idChangedNote')
    finally:
        ctx.close()


def test_pretest_member_then_logs_out(browser):
    ctx, http_url = _pos_ctx(browser)
    try:
        _set_token(ctx, http_url, A)
        p = _start_pos(ctx, http_url)
        answer(p, p.evaluate('__pos.PRE[0].a'))
        _set_token(ctx, http_url, None)
        _wait_token(p, None)
        _finish_pos(p)
        assert _records(p) == [], '會員開始的成績不寫成訪客紀錄'
        assert p.is_visible('#idChangedNote')
    finally:
        ctx.close()


def test_pretest_during_login_link_account_switch(browser):
    """作答途中，另一分頁點開 B 的登入連結（網站確認後把登入資料換成 B），原分頁再完成前測。"""
    ctx, http_url = _pos_ctx(browser)
    try:
        _set_token(ctx, http_url, A)
        p = _start_pos(ctx, http_url)
        answer(p, p.evaluate('__pos.PRE[0].a'))
        m = ctx.new_page()
        m.add_init_script('window.__SBK=%s;' % json.dumps({'user': B}))
        m.goto(http_url(ROOT / '.test-index.html') + '#access_token=x&type=magiclink')
        m.wait_for_function("window.__t&&__t.storeKey()==='%s.u.2'" % KEY, timeout=15000)
        _wait_token(p, '2')
        _finish_pos(p)
        assert _records(p) == [] and p.is_visible('#idChangedNote')
        assert m.evaluate("()=>localStorage.getItem('sr_pos_pre.u.2')") is None
    finally:
        ctx.close()


def test_pretest_a_b_a_not_saved(browser):
    """1/3 補強：作答中另一分頁登入 B、又換回 A，原分頁完成前測：身分曾經改變，不存成績（不算到 A）。"""
    ctx, http_url = _pos_ctx(browser)
    try:
        _set_token(ctx, http_url, A)
        p = _start_pos(ctx, http_url)
        answer(p, p.evaluate('__pos.PRE[0].a'))
        _set_token(ctx, http_url, B)
        _wait_token(p, '2')
        p.wait_for_function('__pos.st.idDirty===true', timeout=5000)
        _set_token(ctx, http_url, A)
        _wait_token(p, '1')
        _finish_pos(p)
        assert _records(p) == [], 'A→B→A：成績不存到 A、B 或訪客'
        assert p.is_visible('#idChangedNote')
    finally:
        ctx.close()
