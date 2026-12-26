"""指令 4（12/26）：15 題詞性前測結果頁的完整方案卡片。

- 保留免費課程與官方 LINE 入口。
- 卡片列出目前可補強的弱點、完整方案提供的學習內容、價格與期限、「查看完整方案」按鈕。
- 價格與期限一律由商品資料取得；讀不到、沒有或不只一個期間制方案時不顯示價格。
- 不出現估分、保證進步或退款承諾。
"""
import json

import pytest

from conftest import ROOT

POS = ROOT / 'pos' / 'index.html'
LB_PLANS = [{'code': 'toeic_90', 'kind': 'period', 'title': 'Score Rescue 多益救分計畫', 'price': 499, 'days': 90}]
ITEMS = ['30 天個人化學習路線，前 14 天集中修復弱點', '完整閱讀練習與中文詳解', '3 回多益閱讀模擬試題', '詞性小課完整 7 課', '錯題複習與學習進度追蹤', 'Day 14、Day 30 階段性重測']   # 12/26 核准第二版
CAT = {'NOUN': '名詞位置', 'ADJ_N': '名詞前的形容詞', 'ADV_V': '修飾動詞的副詞', 'ADV_MOD': '修飾形容詞或副詞的副詞',
       'LINK_ADJ': '連綴動詞後的形容詞補語', 'MAIN_V': '主要動詞位置'}   # 與 pos/index.html 的 CAT 相同
BANNED = ('保證', '退款', '估分', '預估分數', '換算多益', '分數提升', '進步保證')


def _stub(products, fail=False):
    """假 Supabase：events insert 記在 window.__ins；products 的 select().eq() 回傳指定商品（或失敗）"""
    res = json.dumps({'data': None, 'error': {'message': 'fail'}} if fail else {'data': products, 'error': None})
    return ("window.__ins=[];window.supabase={createClient:function(){return {from:function(t){return {"
            "insert:function(row){window.__ins.push([t,row.name]);return Promise.resolve({error:null})},"
            "select:function(){return {eq:function(){return Promise.resolve(%s)}}}}}}}};" % res)


@pytest.fixture
def open_pos(browser):
    ctxs = []

    def _open(products=LB_PLANS, fail=False, width=390, height=844):
        ctx = browser.new_context(viewport={'width': width, 'height': height})
        ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript', body=_stub(products, fail)))
        page = ctx.new_page()
        errs = []
        page.on('pageerror', lambda e: errs.append(str(e)))
        page.goto(POS.as_uri())
        page.wait_for_function('window.__pos')
        ctxs.append((ctx, errs))
        return page

    yield _open
    for ctx, errs in ctxs:
        ctx.close()
        assert not errs, '頁面錯誤：%s' % errs


def finish_pretest(p, wrong=(0, 1)):
    """做完 15 題前測；wrong 指定答錯的題號（從 0 起算）"""
    p.click('#go')
    for i, a in enumerate(p.evaluate('__pos.PRE.map(q=>q.a)')):
        p.click('.opt[data-k="%d"]' % ((a + 1) % 4 if i in wrong else a))
        p.evaluate('window.__pi=__pos.st.pre.i')
        p.click('[data-conf="sure"]')
        p.wait_for_function('__pos.st.pre.i!==window.__pi||!!document.getElementById("trial")')
    p.wait_for_selector('#planCard')


def test_card_shows_weakness_content_price_and_keeps_free_and_line(open_pos):
    p = open_pos()
    finish_pretest(p)
    p.wait_for_selector('#planPrice:not([hidden])')
    assert p.inner_text('#planPrice') == 'NT$499／90 天'
    assert '不自動扣款' in p.inner_text('#planPriceNote')
    weak = p.locator('#planWeak li').all_inner_texts()
    cats = CAT
    first_two = p.evaluate('[__pos.PRE[0].c,__pos.PRE[1].c]')
    assert weak and all(w in cats.values() for w in weak)
    assert cats[first_two[0]] in weak and cats[first_two[1]] in weak       # 答錯的類別列為可補強的弱點
    assert p.locator('#planItems li').all_inner_texts() == ITEMS
    assert p.inner_text('#planLead') == '根據你的弱點，安排每天的練習內容，循序補強多益閱讀能力。'
    assert p.get_attribute('#planLink', 'href') == '../?src=pos_result#pricing' and p.inner_text('#planLink') == '查看完整方案'   # 指令 5：來源參數
    assert p.is_visible('#trial')                                            # 免費課程入口保留
    assert p.get_attribute('#lineQ', 'href').startswith('https://line.me/')   # 官方 LINE 保留
    card = p.inner_text('#planCard')
    for w in BANNED:
        assert w not in card, w


def test_all_correct_lists_speed_and_detail(open_pos):
    p = open_pos()
    finish_pretest(p, wrong=())
    assert p.locator('#planWeak li').all_inner_texts() == ['作答速度與細節（這次 15 題都答對且有把握）']


@pytest.mark.parametrize('kw', [{'fail': True}, {'products': []},
                                {'products': LB_PLANS + [{'code': 'toeic_180', 'kind': 'period', 'title': 'x', 'price': 699, 'days': 180}]},
                                {'products': [{'code': 'toeic_full', 'kind': 'permanent', 'title': 'x', 'price': 499, 'days': None}]}])
def test_no_price_when_products_missing_or_ambiguous(open_pos, kw):
    p = open_pos(**kw)
    finish_pretest(p)
    p.wait_for_function("document.getElementById('planPriceNote').textContent.includes('請見完整方案頁')")
    assert p.is_hidden('#planPrice')
    assert 'NT$' not in p.inner_text('#planCard') and '永久' not in p.inner_text('#planCard')


def test_plan_view_and_click_events(open_pos):
    p = open_pos()
    finish_pretest(p)
    before = [n for _, n in p.evaluate('window.__ins')]
    assert 'pos_plan_view' not in before                                     # 卡片還沒出現在畫面上
    p.locator('#planCard').scroll_into_view_if_needed()
    p.wait_for_function("window.__ins.some(x=>x[1]==='pos_plan_view')")
    p.evaluate("()=>{document.getElementById('planLink').setAttribute('href','#stay')}")   # 測試裡不真的離開頁面
    p.click('#planLink')
    p.wait_for_function("window.__ins.some(x=>x[1]==='pos_plan_click')")
    names = [n for _, n in p.evaluate('window.__ins')]
    assert names.count('pos_plan_view') == 1 and names.count('pos_plan_click') == 1


@pytest.mark.parametrize('size', [(390, 844), (1280, 900)])
def test_card_fits_mobile_and_desktop(open_pos, size):
    p = open_pos(width=size[0], height=size[1])
    finish_pretest(p)
    p.wait_for_selector('#planPrice:not([hidden])')
    box = p.locator('#planCard').bounding_box()
    assert box['width'] <= size[0] and box['x'] >= 0
    assert p.evaluate('document.documentElement.scrollWidth<=window.innerWidth')   # 沒有水平捲軸
