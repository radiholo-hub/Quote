"""指令 6（12/26 Lo 核准版面與草稿）：服務條款 terms.html、退款規範 refund.html。

正式條款文字仍需 Lo 另外核准，所以兩頁都必須保留「草稿」提示；購買視窗的勾選框與轉帳資訊連到這兩頁。
"""
import json
import re

import pytest

from conftest import ROOT, STUB, TEST_PAGE

PAGES = {'terms.html': '服務條款', 'refund.html': '退款規範'}
LB_PLANS = [{'code': 'toeic_90', 'kind': 'period', 'title': 'Score Rescue 多益救分計畫', 'price': 499, 'days': 90, 'sort': 10}]


@pytest.mark.parametrize('name', list(PAGES))
@pytest.mark.parametrize('w', [375, 1280])
def test_page_opens_with_draft_notice_and_fits_mobile(browser, name, w):
    ctx = browser.new_context(viewport={'width': w, 'height': 800})
    try:
        p = ctx.new_page()
        p.goto((ROOT / name).as_uri())
        assert p.inner_text('h1') == PAGES[name]
        assert p.is_visible('#draftNotice') and '草稿' in p.inner_text('#draftNotice')
        assert p.evaluate('document.documentElement.scrollWidth') <= w            # 手機版不會左右捲動
        assert p.get_attribute('meta[name="robots"]', 'content') == 'noindex'
        for other in PAGES:
            assert p.locator('a[href="%s"]' % other).count() >= 1
    finally:
        ctx.close()


def test_terms_match_current_plan_and_make_no_promises():
    t = (ROOT / 'terms.html').read_text(encoding='utf-8')
    for s in ('Score Rescue 多益救分計畫', '499', '90 天', '不自動續訂、不自動扣款', '最長 7 天，且不超過方案到期日',
              '30 天個人化學習路線（前 14 天集中修復弱點）', '3 回多益閱讀模擬試題', '詞性小課完整 7 課', 'Day 14 與 Day 30 階段性重測',
              '原有權益不受影響'):
        assert s in t, s
    text = re.sub(r'<[^>]+>', '', t + (ROOT / 'refund.html').read_text(encoding='utf-8'))
    assert '永久使用' not in text
    assert re.findall(r'.保證', text) == ['不保證']                              # 只有「不保證」，沒有任何保證
    assert '@419zbhxy' in text


def _modal(browser, on):
    src = TEST_PAGE.read_text(encoding='utf-8')
    target = TEST_PAGE
    if on:
        target = ROOT / '.test-index-terms-on.html'
        target.write_text(src.replace('const ECPAY_ON=false;', 'const ECPAY_ON=true;'), encoding='utf-8')
    ctx = browser.new_context(viewport={'width': 390, 'height': 844})
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript',
                                                       body='window.__SBK=%s;' % json.dumps({'products': LB_PLANS}) + STUB))
    p = ctx.new_page()
    p.goto(target.as_uri())
    p.wait_for_function("document.querySelector('#pricing [data-price]').textContent==='NT$499'")
    p.click('#planBuyBtn')
    p.wait_for_selector('#modal:not([hidden])')
    return ctx, p, target


@pytest.mark.parametrize('on', [False, True])
def test_buy_modal_links_to_terms_and_refund(browser, on):
    ctx, p, target = _modal(browser, on)
    try:
        if on:
            # 12/28 Lo 核准 A：開放線上付款時轉帳預設收合；先確認收合、點「改用轉帳付款」展開，再做原斷言
            assert p.evaluate("()=>document.querySelector('#payAlt').open") is False and p.is_hidden('#copyAcct')
            p.click('#payAltSum')
            assert p.evaluate("()=>document.querySelector('#payAlt').open") is True
        assert p.is_visible('#payTerms a[href="terms.html"]') and p.is_visible('#payTerms a[href="refund.html"]')
        if on:
            assert p.is_visible('.pay-agree a[href="terms.html"]') and p.is_visible('.pay-agree a[href="refund.html"]')
        assert p.get_attribute('#payTerms a[href="terms.html"]', 'target') == '_blank'
    finally:
        ctx.close()
        if on:
            target.unlink(missing_ok=True)
