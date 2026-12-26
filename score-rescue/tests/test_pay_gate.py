"""人工轉帳入口（12/26 Lo 指示 A1、A3）。

商品資料載入中、讀取失敗或沒有可買的方案時：購買視窗不顯示銀行帳號、不能複製帳號、沒有可操作的付款按鈕，
只留「重新載入方案」與「加官方 LINE 詢問方案」；讀到上架方案後才出現轉帳資訊。
測試頁的銀行資料一律是虛構值；CI 不再把截圖以 base64 印在執行紀錄，只上傳 artifact。
"""
import json

import pytest

from conftest import FAKE_ACCT, ROOT, TEST_PAGE, real_acct
from test_ecpay_checkout import ON_PAGE, _page

LB_PLANS = [{'code': 'toeic_90', 'kind': 'period', 'title': 'Score Rescue 多益救分計畫', 'price': 499, 'days': 90, 'sort': 10}]
WORKFLOW = ROOT.parent / '.github' / 'workflows' / 'score-rescue-tests.yml'


@pytest.fixture
def pages(browser):
    made = []

    def _open(*a, **k):
        app = _page(browser, *a, **k)
        made.append(app)
        return app
    yield _open
    for a in made:
        a.ctx.close()
    if ON_PAGE.exists():
        ON_PAGE.unlink()


def _open_modal(app):
    app.page.click('#planBuyBtn')
    app.page.wait_for_selector('#modal:not([hidden])')
    app.page.wait_for_timeout(200)


def _assert_gated(app):
    p = app.page
    assert p.is_hidden('#payBox') and p.is_hidden('#copyAcct')
    assert p.inner_text('#payAcct') == '' and p.inner_text('#payBank') == ''
    assert FAKE_ACCT not in p.inner_text('#modal')
    assert p.is_visible('#payGate') and p.is_visible('#payReload')
    assert p.inner_text('#lineBtn') == '加官方 LINE 詢問方案'
    assert p.get_attribute('#lineBtn', 'href').startswith('https://line.me/R/ti/p/')
    visible_pay = p.evaluate("[...document.querySelectorAll('#modal button,#modal a')].filter(b=>b.offsetParent&&!b.disabled)"
                             ".filter(b=>!/^(terms|refund)\\.html$/.test(b.getAttribute('href')||''))"   # 條款連結不是付款按鈕
                             ".map(b=>b.id).filter(id=>id!=='mClose'&&id!=='payReload'&&id!=='lineBtn')")
    assert visible_pay == [], visible_pay                       # 沒有其他可操作的付款按鈕


def _assert_open(app):
    p = app.page
    assert p.is_visible('#payBox') and p.is_visible('#copyAcct') and p.is_hidden('#payGate')
    assert p.inner_text('#payAcct') == FAKE_ACCT
    assert p.inner_text('#lineBtn') == '轉帳後加官方 LINE 回報'


@pytest.mark.parametrize('on', [False, True])
def test_products_fail_hides_bank_account_and_copy(pages, on):
    app = pages(on, sb={'fail': ['products']})
    app.page.wait_for_function("document.querySelector('#promoDesc').textContent.includes('讀不到')")
    _open_modal(app)
    _assert_gated(app)
    assert '讀不到' in app.page.inner_text('#payGateMsg')
    app.page.evaluate("document.querySelector('#copyAcct').click()")   # 就算被叫用也不複製
    assert app.page.inner_text('#copyAcct') == '複製帳號'


def test_no_sellable_product_hides_bank_account(pages):
    app = pages(False, sb={'products': []})
    app.page.wait_for_function("document.querySelector('#promoDesc').textContent.includes('讀不到')")
    _open_modal(app)
    _assert_gated(app)


def test_loading_hides_then_shows_after_products_arrive(pages):
    app = pages(False, sb={'products': LB_PLANS, 'productsDelay': 2500})
    _open_modal(app)
    _assert_gated(app)
    assert '載入中' in app.page.inner_text('#payGateMsg') and app.page.is_disabled('#payReload')
    app.page.wait_for_selector('#payBox:not([hidden])', timeout=8000)
    _assert_open(app)


def test_reload_button_retries_and_line_is_question_not_payment(pages):
    app = pages(False, sb={'fail': ['products']})
    app.page.wait_for_function("document.querySelector('#promoDesc').textContent.includes('讀不到')")
    _open_modal(app)
    app.page.evaluate("window.__SBK.fail=[];window.__SBK.products=%s" % json.dumps(LB_PLANS))
    app.page.click('#payReload')
    app.page.wait_for_selector('#payBox:not([hidden])', timeout=8000)
    _assert_open(app)


def test_sellable_product_shows_transfer_info(pages):
    app = pages(False, sb={'products': LB_PLANS})
    app.page.wait_for_function("document.querySelector('#pricing [data-price]').textContent==='NT$499'")
    _open_modal(app)
    _assert_open(app)


def test_test_page_and_shots_never_contain_real_bank_account(browser):   # browser：先建立測試頁
    real = real_acct()
    assert real and real != FAKE_ACCT
    assert real not in TEST_PAGE.read_text(encoding='utf-8')
    for f in (ROOT / 'tests').glob('*.py'):
        assert real not in f.read_text(encoding='utf-8'), f.name


def test_ci_uploads_screenshots_as_artifact_only():
    wf = WORKFLOW.read_text(encoding='utf-8')
    assert 'SHOT-BEGIN' not in wf and 'base64' not in wf      # 不再把截圖印在執行紀錄
    assert 'actions/upload-artifact' in wf and 'SR_SHOTS' in wf
