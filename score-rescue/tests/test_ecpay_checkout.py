"""線上付款（綠界）購買流程：上線開關預設關閉；開啟時需登入、金額由伺服器決定、只送往綠界網址；返回商店只提示、不自行開通。"""
import json
from urllib.parse import parse_qs

import pytest

from conftest import ROOT, App, STUB, TEST_PAGE

ON_PAGE = ROOT / '.test-index-ecpay.html'
FIELDS = {'MerchantID': '3002607', 'MerchantTradeNo': 'SR2612150000000ABC', 'TotalAmount': '499', 'CheckMacValue': 'X'}


def _page(browser, on, sb=None, create=None, url=None):
    """create：假的 ecpay-create 回應 (status, body)。回傳 app；app.calls 記錄 ecpay-create 請求，app.posted 記錄送往綠界的表單。"""
    src = TEST_PAGE.read_text(encoding='utf-8')
    assert src.count('const ECPAY_ON=false;') == 1
    target = TEST_PAGE
    if on:
        ON_PAGE.write_text(src.replace('const ECPAY_ON=false;', 'const ECPAY_ON=true;'), encoding='utf-8')
        target = ON_PAGE
    ctx = browser.new_context(viewport={'width': 390, 'height': 900})
    ctx.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript',
                                                       body='window.__SBK=%s;' % json.dumps(sb or {}) + STUB))
    calls, posted = [], []
    status, body = create or (200, {'action': 'https://payment-stage.ecpay.com.tw/Cashier/AioCheckOut/V5', 'fields': FIELDS, 'tradeNo': 'SR2612150000000ABC', 'amount': 499})

    def on_create(r):
        if r.request.method == 'OPTIONS':
            return r.fulfill(status=204, headers={'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Headers': '*'})
        calls.append({'auth': r.request.headers.get('authorization'), 'body': json.loads(r.request.post_data or '{}')})
        r.fulfill(status=status, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=json.dumps(body))
    ctx.route('**/functions/v1/ecpay-create', on_create)

    def on_ecpay(r):
        posted.append(parse_qs(r.request.post_data or ''))
        r.fulfill(status=200, content_type='text/html', body='<p id="ecpay">ECPAY</p>')
    ctx.route('https://payment-stage.ecpay.com.tw/**', on_ecpay)
    page = ctx.new_page()
    app = App(page)
    app.ctx, app.calls, app.posted = ctx, calls, posted
    page.goto(target.as_uri() + (url or ''))
    page.wait_for_function('window.__t&&window.__t.S')
    page.wait_for_timeout(300)
    return app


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


def open_buy(app):
    app.page.click('#planBuyBtn')
    app.page.wait_for_selector('#modal:not([hidden])')


def test_switch_off_by_default_only_transfer(pages):
    src = (ROOT / 'index.html').read_text(encoding='utf-8')
    assert src.count('const ECPAY_ON=false;') == 1                     # 正式切換前不得開啟
    app = pages(False)
    assert app.page.inner_text('#planBuyBtn') == '轉帳購買完整方案'
    open_buy(app)
    assert app.page.is_hidden('#payOnline') and app.page.inner_text('#mTitle') == '轉帳訂購'
    assert app.calls == []


def test_logged_in_goes_to_ecpay_with_server_fields(pages):
    app = pages(True)
    assert app.page.inner_text('#planBuyBtn') == '購買完整方案'
    open_buy(app)
    assert app.page.is_visible('#payOnline') and app.page.is_visible('#copyAcct')   # 轉帳仍可用
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#ecpay')
    assert len(app.calls) == 1 and app.calls[0]['auth'].startswith('Bearer ')
    back = app.calls[0]['body']['back']
    assert back.endswith('?pay=back#pricing') and 'amount' not in app.calls[0]['body']   # 前端不送金額
    assert app.posted == [{k: [v] for k, v in FIELDS.items()}]                           # 原封不動送出伺服器簽好的欄位


def test_not_logged_in_asks_login_first(pages):
    app = pages(True, sb={'user': None})
    open_buy(app)
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#authModal:not([hidden])')
    assert app.calls == [] and app.posted == []


def test_already_paid_does_not_charge_again(pages):
    app = pages(True, create=(200, {'already': True}))
    open_buy(app)
    app.page.click('#payOnlineBtn')
    app.page.wait_for_function("document.querySelector('#payOnlineMsg').textContent.includes('已經開通')")
    assert app.posted == []


@pytest.mark.parametrize('status,body', [(500, {'error': 'order_failed'}),
                                         (200, {'action': 'https://evil.example/pay', 'fields': FIELDS})])
def test_failure_or_unexpected_action_never_submits(pages, status, body):
    app = pages(True, create=(status, body))
    open_buy(app)
    app.page.click('#payOnlineBtn')
    app.page.wait_for_function("document.querySelector('#payOnlineMsg').textContent.includes('無法建立訂單')")
    assert app.posted == [] and not app.page.is_disabled('#payOnlineBtn')


def test_back_from_ecpay_only_hints_and_rechecks_server(pages):
    app = pages(True, url='?pay=back#pricing')
    app.page.wait_for_function("document.body.innerText.includes('已回到網站')")
    assert 'pay=back' not in app.page.url
    assert app.page.evaluate('window.__t.S.paid') is False      # 不因為回到網站就當作已付款
