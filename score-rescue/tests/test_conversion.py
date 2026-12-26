"""前測 → 免費試學轉換：結果頁按鈕位置、依弱點推薦第 1／2／3 課、推薦曝光與點擊、第 1～3 課開始與完成、
官方 LINE 入口；主站瀏覽、方案區曝光、購買視窗 LINE 點擊；優惠日期文案。"""
import pytest

from conftest import ROOT, STUB, TEST_PAGE

POS = ROOT / 'pos' / 'index.html'
# 假 Supabase：每筆事件印到 console，換頁後也收得到
LOG_STUB = ("window.supabase={createClient:function(){return {from:function(t){return {insert:function(row){"
            "console.log('__ev:'+row.name);return Promise.resolve({error:null})}}}}}};")
LINE = 'https://line.me/R/ti/p/@419zbhxy'


def open_pos(browser, w=390, h=844, query=''):
    ctx = browser.new_context(viewport={'width': w, 'height': h})
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=LOG_STUB))
    ctx.route('https://line.me/**', lambda r: r.fulfill(status=200, body='line'))
    p = ctx.new_page()
    ev, errs = [], []
    p.on('console', lambda m: m.text.startswith('__ev:') and ev.append(m.text[5:]))
    p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto(POS.as_uri() + query)
    p.wait_for_function('window.__pos')
    return ctx, p, ev, errs


def pretest(p, wrong_codes):
    p.click('#go')
    for a, c in p.evaluate('__pos.PRE.map(q=>[q.a,q.c])'):
        p.click('.opt[data-k="%d"]' % (((a + 1) % 4) if c in wrong_codes else a))
        p.evaluate('window.__pi=__pos.st.pre.i')
        p.click('[data-conf="sure"]')
        p.wait_for_function('__pos.st.pre.i!==window.__pi||!!document.getElementById("trial")')
    p.evaluate('scrollTo(0,0)')
    p.wait_for_timeout(400)


def top_of(p, sel):
    return p.evaluate("document.querySelector(%r).getBoundingClientRect()" % sel)


def test_next_step_right_after_score_and_main_weakness(browser):
    """兩個弱點時：分數 → 主要弱點＋推薦課程與按鈕（同一張卡）→ 第二個弱點 → 各類作答 → 每題解析 → 完整方案卡片 → 官方 LINE。"""
    ctx, p, ev, errs = open_pos(browser)
    try:
        pretest(p, ['ADV_V', 'ADJ_N'])
        order = p.evaluate("""[...document.querySelectorAll('#app .stack > *')].map(e=>
            e.id==='planCard'?'plan':e.id==='nextStep'?'next':e.classList.contains('dir')?'dir':e.matches('details')?'review':e.querySelector('#lineQ')?'line':e.tagName==='H1'?'h1':e.classList.contains('score')?'score':e.tagName==='P'?'note':e.querySelector('table')?'table':'?')""")
        # 12/26 指令 4（Lo 核准）：完整方案卡片加在每題解析之後、官方 LINE 之前；原本 8 個區塊與順序照舊逐一檢查
        assert order == ['h1', 'score', 'note', 'next', 'dir', 'table', 'review', 'plan', 'line'], order
        assert '修飾動詞的副詞' in p.inner_text('#nextStep') or '名詞前的形容詞' in p.inner_text('#nextStep'), '主要弱點在推薦卡裡'
        b = top_of(p, '#trial')
        assert b['top'] + b['height'] <= 844, '手機第一個畫面就看得到免費試學按鈕'
        assert not errs
    finally:
        ctx.close()


@pytest.mark.parametrize('codes,rec,href', [
    (['ADV_V'], 1, None), (['NOUN'], 2, 'l2.html'), (['MAIN_V'], 3, 'l3.html'),
    (['NOUN', 'ADV_V'], 1, None), (['MAIN_V', 'NOUN'], 2, 'l2.html'),   # 同樣錯 3 題時依類別順序，推薦第一個（主要）弱點的課
])
def test_recommends_lesson_by_main_weakness(browser, codes, rec, href):
    ctx, p, ev, errs = open_pos(browser)
    try:
        pretest(p, codes)
        first = p.inner_text('#nextStep h3')
        assert {1: ('形容詞', '副詞'), 2: ('名詞位置',), 3: ('主要動詞',)}[rec] and any(k in first for k in {1: ('形容詞', '副詞'), 2: ('名詞位置',), 3: ('主要動詞',)}[rec]), first
        if href:
            assert p.get_attribute('#recLesson', 'href') == href
            assert p.inner_text('#recLesson') == '開始免費補強第 %d 課' % rec
            assert p.inner_text('#trial') == '或從第 1 課開始'
        else:
            assert not p.query_selector('#recLesson') and p.inner_text('#trial') == '開始免費補強第 1 課'
        assert 'pos_rec_l%d_seen' % rec in ev, '推薦按鈕出現在畫面上就記曝光'
    finally:
        ctx.close()


@pytest.mark.parametrize('codes,n,page', [(['NOUN'], 2, 'l2.html'), (['MAIN_V'], 3, 'l3.html')])
def test_rec_click_then_lesson_start(browser, codes, n, page):
    ctx, p, ev, errs = open_pos(browser)
    try:
        pretest(p, codes)
        p.click('#recLesson')
        p.wait_for_url('**/pos/' + page)
        p.wait_for_function('window.__pos')
        p.wait_for_timeout(400)
        assert ev.index('pos_rec_l%d_seen' % n) < ev.index('pos_rec_l%d_click' % n) < ev.index('pos_l%d_start' % n)
        assert 'pos_trial_click' not in ev and 'pos_rec_l1_click' not in ev
    finally:
        ctx.close()


def test_lesson1_from_secondary_button_is_not_rec_click(browser):
    ctx, p, ev, errs = open_pos(browser)
    try:
        pretest(p, ['NOUN'])
        p.click('#trial')
        p.wait_for_timeout(300)
        assert 'pos_trial_click' in ev and 'pos_l1_start' in ev
        assert 'pos_rec_l1_click' not in ev and 'pos_rec_l2_click' not in ev, '推薦第 2 課時，點「或從第 1 課開始」不算推薦點擊'
    finally:
        ctx.close()


def test_rec_seen_only_when_button_in_view(browser):
    """小螢幕（iPhone SE 375×667）、兩個弱點：按鈕還沒捲到畫面裡之前不算曝光。"""
    ctx, p, ev, errs = open_pos(browser, 375, 400)
    try:
        pretest(p, ['ADV_V', 'ADJ_N'])
        assert 'pos_rec_l1_seen' not in ev
        p.locator('#trial').scroll_into_view_if_needed()
        p.wait_for_timeout(400)
        assert ev.count('pos_rec_l1_seen') == 1
    finally:
        ctx.close()


def test_line_entry_optional_and_tracked(browser):
    ctx, p, ev, errs = open_pos(browser)
    try:
        pretest(p, ['NOUN'])
        a = p.query_selector('#lineQ')
        assert a.get_attribute('href') == LINE and a.get_attribute('target') == '_blank'
        assert '選擇性' in p.inner_text('#app')
        with ctx.expect_page():
            p.click('#lineQ')
        p.wait_for_timeout(300)
        assert ev.count('pos_line_click') == 1
        assert p.query_selector('#recLesson'), '點 LINE 不影響原頁面，可以繼續試學'
    finally:
        ctx.close()


def test_l1_start_and_pos_view(browser):
    ctx, p, ev, errs = open_pos(browser)
    try:
        p.wait_for_timeout(300)
        assert ev == ['pos_view']
        pretest(p, ['ADV_V'])
        p.click('#trial')
        p.wait_for_timeout(300)
        assert ev.index('pos_rec_l1_click') < ev.index('pos_l1_start')
    finally:
        ctx.close()


def test_pos_debug_and_preview_hosts_send_nothing(browser):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.add_init_script('window.__EV_TEST=false;')   # 非正式站（本機、預覽站）
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=LOG_STUB))
    p = ctx.new_page()
    ev = []
    p.on('console', lambda m: m.text.startswith('__ev:') and ev.append(m.text[5:]))
    try:
        p.goto(POS.as_uri())
        p.wait_for_function('window.__pos')
        pretest(p, ['NOUN'])
        p.click('#trial')
        p.wait_for_timeout(400)
        assert ev == []
    finally:
        ctx.close()


# ---------- 主站 ----------
def boot_main(browser, h=844):
    ctx = browser.new_context(viewport={'width': 390, 'height': h})
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB))
    ctx.route('https://line.me/**', lambda r: r.fulfill(status=200, body='line'))
    page = ctx.new_page()
    ins = []
    page.on('console', lambda m: m.text.startswith('__ins:') and ins.append(m.text[6:]))
    page.goto(TEST_PAGE.as_uri())
    page.wait_for_function('window.__t&&window.__t.S')
    page.wait_for_timeout(400)
    return ctx, page, ins


def test_home_view_pricing_seen_and_line_click(browser):
    ctx, page, ins = boot_main(browser)
    try:
        assert ins.count('home_view') == 1
        assert 'pricing_seen' not in ins, '方案區還沒捲到畫面裡'
        page.locator('#pricing').scroll_into_view_if_needed()
        page.wait_for_timeout(400)
        assert ins.count('pricing_seen') == 1
        page.click('#pricing [data-modal]')
        page.wait_for_timeout(200)
        assert 'buy_modal_open' in ins
        assert page.get_attribute('#lineBtn', 'href') == LINE
        with ctx.expect_page():
            page.click('#lineBtn')
        page.wait_for_timeout(300)
        assert ins.count('line_pay_click') == 1
    finally:
        ctx.close()


@pytest.mark.parametrize('now,promo', [('2026-11-30T23:59:00+08:00', True), ('2026-12-01T00:00:30+08:00', False)])
def test_promo_copy_and_restore_date(browser, now, promo):
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.add_init_script("""(()=>{const T=new Date(%r).getTime(),D=Date,o=D.now();
      window.Date=class extends D{constructor(...a){super(...(a.length?a:[T+(D.now()-o)]))} static now(){return T+(D.now()-o)}}})();""" % now)
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUB))
    page = ctx.new_page()
    try:
        page.goto(TEST_PAGE.as_uri())
        page.wait_for_function('window.__t&&window.__t.S')
        t = page.inner_text('#pricing')
        if promo:
            assert 'NT$399' in t and '至 11/30 止；12/1 起恢復 NT$499' in t
        else:
            assert 'NT$499' in t and 'NT$399' not in t and '優惠' not in page.inner_text('#promoDesc')
    finally:
        ctx.close()


@pytest.mark.parametrize('codes,score', [([], '15／15'), (['NOUN'], '12／15'), (['ADV_V', 'ADJ_N'], '9／15')])
def test_score_big_number_and_rate(browser, codes, score):
    ctx, p, ev, errs = open_pos(browser)
    try:
        pretest(p, codes)
        n, of = score.split('／')
        assert p.inner_text('#scoreNum').replace('\n', '') == score
        assert p.inner_text('#scorePct') == '答對率 %d%%' % round(int(n) / int(of) * 100)
        assert '不換算多益分數' in p.inner_text('#app')
        fs = p.evaluate("parseFloat(getComputedStyle(document.getElementById('scoreNum')).fontSize)")
        assert fs >= 36, '分數比內文醒目'
    finally:
        ctx.close()


def test_perfect_score_card(browser):
    ctx, p, ev, errs = open_pos(browser)
    try:
        pretest(p, [])
        assert p.inner_text('#nextStep h3') == '本次表現穩定'
        assert p.inner_text('#trial') == '開始免費試學第 1 課', '滿分沒有要補強的弱點，按鈕改用「試學」'
        assert not p.query_selector('#recLesson') and not p.query_selector('.dir')
    finally:
        ctx.close()


@pytest.mark.parametrize('codes', [['ADV_V', 'ADJ_N'], ['NOUN', 'MAIN_V'], ['MAIN_V', 'LINK_ADJ']])
def test_iphone_se_two_weaknesses_button_in_first_screen(browser, codes):
    ctx, p, ev, errs = open_pos(browser, 375, 667)
    try:
        pretest(p, codes)
        assert len(p.query_selector_all('.dir')) == 1, '兩個弱點：一個在推薦卡、一個在下面'
        b = top_of(p, '#recLesson' if p.query_selector('#recLesson') else '#trial')
        assert b['top'] >= 0 and b['top'] + b['height'] <= 667, ('主要試學按鈕完整出現在 iPhone SE 第一個畫面', b)
    finally:
        ctx.close()


def test_wrong_sure_wording(browser):
    ctx, p, ev, errs = open_pos(browser)
    try:
        pretest(p, ['NOUN'])   # 答錯時都按「有把握」
        t = p.inner_text('#nextStep')
        assert '是你原本有把握、卻答錯的題目' in t and '答錯時有把握' not in t
    finally:
        ctx.close()


def test_all_event_names_fit_events_table_rule():
    """所有寫入 events 的名稱都符合正式資料表的檢查規則 ^[a-z0-9_]{1,40}$（正式 Supabase 已另外以 anon 身分實測寫入並回復）。"""
    import re
    names = set()
    for f in ('index.html', 'pos/index.html', 'pos/l2.html', 'pos/l3.html'):
        src = (ROOT / f).read_text(encoding='utf-8')
        names |= set(re.findall(r"logEvent\('([^']+)'", src))
        names |= set(re.findall(r":'((?:pos|diag|result|home|line)_[a-z0-9_]+)'", src))
    names |= {'pos_rec_l%d_%s' % (n, k) for n in (1, 2, 3) for k in ('seen', 'click')}
    bad = [n for n in names if not re.fullmatch(r'[a-z0-9_]{1,40}', n)]
    assert not bad and {'home_view', 'pricing_seen', 'line_pay_click', 'pos_view', 'pos_line_click', 'pos_l3_done'} <= names
