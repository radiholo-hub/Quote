"""手機版（375／390／430px）實際從前測結果頁點「查看完整方案」進主站方案區（12/26 Lo 指示 A2）。

用本機 HTTP 伺服器提供 score-rescue/（卡片連結是 ../?src=pos_result#pricing，file:// 打不開資料夾網址），
主站首頁換成測試頁（.test-index.html，銀行帳號為虛構值）。Supabase 一律是假伺服器，不送出事件。

檢查：落點時方案區標題與方案名稱不在固定導覽列底下；往下捲動時購買按鈕可以點（沒有被導覽列擋住）；購買視窗在導覽列之上。
設定 SR_SHOTS 時另存一般 viewport 截圖（非元素截圖）。
"""
import functools
import http.server
import json
import os
import pathlib
import threading

import pytest

from conftest import ROOT, STUB, TEST_PAGE

LB_PLANS = [{'code': 'toeic_90', 'kind': 'period', 'title': 'Score Rescue 多益救分計畫', 'price': 499, 'days': 90, 'sort': 10}]
POS_STUB = ("window.supabase={createClient:function(){return {from:function(t){return {"
            "insert:function(){return Promise.resolve({error:null})},"
            "select:function(){return {eq:function(){return Promise.resolve(%s)}}}}}}}};" % json.dumps({'data': LB_PLANS, 'error': None}))
MAIN_STUB = 'window.__SBK=%s;' % json.dumps({'user': None, 'products': LB_PLANS}) + STUB
OUT = os.environ.get('SR_SHOTS')


class _Handler(http.server.SimpleHTTPRequestHandler):
    def translate_path(self, path):
        p = path.split('?', 1)[0].split('#', 1)[0]
        if p in ('/', '/index.html'):
            return str(TEST_PAGE)
        return super().translate_path(path)

    def log_message(self, *a):
        pass


@pytest.fixture(scope='module')
def server(browser):   # browser fixture 先建立測試頁
    httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(_Handler, directory=str(ROOT)))
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    yield 'http://127.0.0.1:%d' % httpd.server_address[1]
    httpd.shutdown()


def _shot(page, name):
    if OUT:
        pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(pathlib.Path(OUT) / (name + '.png')))


def _land(browser, server, w, h):
    ctx = browser.new_context(viewport={'width': w, 'height': h}, is_mobile=True, has_touch=True, device_scale_factor=2)
    ctx.add_init_script('window.__EV_TEST=false;')
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(
        status=200, content_type='application/javascript',
        body=POS_STUB if '/pos/' in (r.request.frame.url if r.request.frame else '') else MAIN_STUB))
    p = ctx.new_page()
    p.goto(server + '/pos/index.html')
    p.wait_for_function('window.__pos')
    p.click('#go')
    for i, a in enumerate(p.evaluate('__pos.PRE.map(q=>q.a)')):
        p.click('.opt[data-k="%d"]' % ((a + 1) % 4 if i in (0, 1, 4) else a))
        p.evaluate('window.__pi=__pos.st.pre.i')
        p.click('[data-conf="sure"]')
        p.wait_for_function('__pos.st.pre.i!==window.__pi||!!document.getElementById("trial")')
    p.wait_for_selector('#planPrice:not([hidden])')
    p.locator('#planLink').scroll_into_view_if_needed()
    p.click('#planLink')
    p.wait_for_url('**/?src=pos_result#pricing')
    p.wait_for_function("document.querySelector('#pricing [data-price]').textContent==='NT$499'")
    p.wait_for_timeout(800)   # 等版面穩定
    return ctx, p


def _rect(p, sel):
    return p.evaluate("s=>{const r=document.querySelector(s).getBoundingClientRect();return {top:r.top,bottom:r.bottom}}", sel)


@pytest.mark.parametrize('w,h', [(375, 812), (390, 844), (430, 932)])
def test_pos_card_link_lands_on_pricing_not_under_nav(browser, server, w, h):
    ctx, p = _land(browser, server, w, h)
    try:
        nav = _rect(p, 'header.site')
        head = _rect(p, '#pricing h2')
        title = _rect(p, '#paidPlanTitle')
        assert nav['top'] == 0, nav                                  # 導覽列固定在上方
        assert head['top'] >= nav['bottom'] - 1, (nav, head)         # 方案區標題沒有被導覽列蓋住
        assert nav['bottom'] <= title['top'] < h, (nav, title)       # 方案名稱在畫面內、不在導覽列底下
        _shot(p, 'A2-land-%d' % w)
        # 往下捲動：購買按鈕可以點（Playwright 點擊前會確認按鈕沒有被其他元素擋住）
        p.mouse.wheel(0, 500)
        p.wait_for_timeout(400)
        _shot(p, 'A2-scroll-%d' % w)
        btn = _rect(p, '#planBuyBtn')
        if btn['top'] < nav['bottom'] or btn['bottom'] > h:
            p.locator('#planBuyBtn').scroll_into_view_if_needed()
        p.click('#planBuyBtn', timeout=5000)
        p.wait_for_selector('#modal:not([hidden])')
        top = p.evaluate("(()=>{const r=document.querySelector('#modal .modal-box').getBoundingClientRect();"
                         "const e=document.elementFromPoint(r.left+r.width/2,r.top+12);return !!e&&!!e.closest('.modal-box')})()")
        assert top, '購買視窗上緣被導覽列蓋住'
        p.wait_for_timeout(200)
        _shot(p, 'A2-buy-modal-%d' % w)
    finally:
        ctx.close()
