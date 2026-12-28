"""線上付款（綠界）購買流程：上線開關預設關閉；開啟時需登入、金額由伺服器決定、只送往綠界網址；返回商店只提示、不自行開通。"""
import json
from urllib.parse import parse_qs

import pytest

from conftest import ROOT, App, STUB, TEST_PAGE

ON_PAGE = ROOT / '.test-index-ecpay.html'
FIELDS = {'MerchantID': '3002607', 'MerchantTradeNo': 'SR2612150000000ABC', 'TotalAmount': '499', 'CheckMacValue': 'X'}


def _page(browser, on, sb=None, create=None, url=None, sale_start=None):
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
    if sale_start:   # 模擬正式啟用期間制後的起始文案（SALE_START）
        ctx.add_init_script('window.__SALE_START__=%s;' % json.dumps(sale_start))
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


def open_buy(app, agree=True):
    # 12/26：已付費會員（非續購期間）的方案卡不再顯示購買按鈕，改由網站本身開啟購買視窗，驗證視窗內容不變
    if app.page.is_visible('#planBuyBtn'):
        app.page.click('#planBuyBtn')
    else:
        app.page.evaluate("window.__t.openModal('30')")
    app.page.wait_for_selector('#modal:not([hidden])')
    if agree and app.page.is_visible('#payAgree'):
        app.page.check('#payAgree')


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
    # 12/28 Lo 核准 A：開放線上付款時轉帳預設收合；先確認收合、點「改用轉帳付款」展開，再做原斷言
    assert app.page.evaluate("()=>document.querySelector('#payAlt').open") is False and app.page.is_hidden('#copyAcct')
    app.page.click('#payAltSum')
    assert app.page.evaluate("()=>document.querySelector('#payAlt').open") is True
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


# ---- 12/18：同意條款、期間制方案選擇、續購／升級、到期提醒 ----
PLANS = [{'code': 'toeic_90', 'kind': 'period', 'title': '英文助攻隊 多益 90 天衝刺版', 'price': 299, 'days': 90, 'sort': 10},
         {'code': 'toeic_365', 'kind': 'period', 'title': '英文助攻隊 多益 365 天完整版', 'price': 499, 'days': 365, 'sort': 20}]


def _in_days(n):
    import datetime
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=n, hours=-1)).isoformat()


def test_must_agree_terms_before_paying(pages):
    app = pages(True)
    open_buy(app, agree=False)
    app.page.click('#payOnlineBtn')
    app.page.wait_for_function("document.querySelector('#payOnlineMsg').textContent.includes('同意服務條款')")
    assert app.calls == [] and app.posted == []


def test_no_period_plans_keeps_single_plan_and_sends_no_product(pages):
    app = pages(True)
    open_buy(app)
    assert app.page.is_hidden('#payPlans')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#ecpay')
    assert 'product' not in app.calls[0]['body'] and 'upgrade' not in app.calls[0]['body']   # 伺服器用預設永久方案


def test_period_plans_listed_from_products_and_chosen_plan_sent(pages):
    app = pages(True, sb={'products': PLANS})
    app.page.wait_for_function("document.querySelector('[data-price]').textContent.includes('起')")
    assert app.page.inner_text('[data-price]') == 'NT$299 起'
    open_buy(app)
    labels = app.page.locator('#payPlans .pay-plan').all_inner_texts()
    assert len(labels) == 2 and '90 天' in labels[0] and 'NT$499' in labels[1]          # 未付費：沒有升級選項
    assert app.page.is_checked('#payPlans input[value="toeic_365"]')
    app.page.check('#payPlans input[value="toeic_90"]')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#ecpay')
    b = app.calls[0]['body']
    assert b['product'] == 'toeic_90' and b['upgrade'] is False and 'amount' not in b


def test_member_sees_days_left_banner_renew_and_upgrade(pages):
    app = pages(True, sb={'paid': True, 'products': PLANS, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _in_days(5)}})
    app.page.wait_for_selector('#entBanner:not([hidden])')
    assert '剩 5 天' in app.page.inner_text('#entBanner') and '剩 5 天' in app.page.inner_text('#entNote')
    assert '不會自動扣款' in app.page.inner_text('#entNote')
    app.page.click('#entBanner button[data-modal="renew"]')
    app.page.wait_for_selector('#modal:not([hidden])')
    assert app.page.is_checked('#payPlans input[value="toeic_90"]:not([data-upgrade="1"])')   # 續購預設最短方案
    assert app.page.is_visible('#payRenewNote') and '接在這天之後' in app.page.inner_text('#payRenewNote')
    app.page.check('#payPlans input[data-upgrade="1"]')
    app.page.check('#payAgree')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#ecpay')
    assert app.calls[0]['body']['product'] == 'toeic_365' and app.calls[0]['body']['upgrade'] is True


def test_long_validity_no_banner_permanent_no_note(pages):
    app = pages(True, sb={'paid': True, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _in_days(40)}})
    app.page.click('#tabbar [data-tab="mine"]')                                     # 12/28 Lo 核准二-4：權益說明移到「我的」
    app.page.wait_for_selector('#entNote:not([hidden])')
    assert app.page.is_hidden('#entBanner')
    perm = pages(True, sb={'paid': True, 'paidRow': {'email': 'a@b.c', 'permanent': True, 'ends_at': None}})
    perm.page.wait_for_timeout(300)
    assert perm.page.is_hidden('#entNote') and perm.page.is_hidden('#entBanner')


def test_upgrade_not_available_message(pages):
    app = pages(True, sb={'paid': True, 'products': PLANS, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _in_days(30)}},
                create=(409, {'error': 'no_upgrade_base'}))
    open_buy(app)
    app.page.check('#payPlans input[data-upgrade="1"]')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_function("document.querySelector('#payOnlineMsg').textContent.includes('沒有可以升級')")
    assert app.posted == [] and not app.page.is_disabled('#payOnlineBtn')


def test_offline_fallback_never_past_plan_end(pages):
    """連不上伺服器時沿用付費資格最多 7 天，但期間制不會超過方案到期日。"""
    app = pages(False, sb={'paid': True, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _in_days(2)}})
    app.page.wait_for_function("window.__t.S.paid===true")
    rec = app.page.evaluate("JSON.parse(localStorage.getItem('sr_paid_ok'))")
    assert 1.9 * 864e5 < rec['until'] - rec['at'] < 2.2 * 864e5
    end = app.page.evaluate('window.__t.fallbackUntil()')
    assert abs(end - rec['until']) < 1000


# ---- 12/20 第一輪審查：期間制上架後的文案、商品載入失敗保護、180 天方案、永久會員顯示 ----
PLANS_C = [{'code': 'toeic_90', 'kind': 'period', 'title': '英文助攻隊 多益 90 天方案', 'price': 399, 'days': 90, 'sort': 10},
           {'code': 'toeic_180', 'kind': 'period', 'title': '英文助攻隊 多益 180 天方案', 'price': 699, 'days': 180, 'sort': 20},
           {'code': 'toeic_full', 'kind': 'permanent', 'title': '英文助攻隊 多益完整方案', 'price': 499, 'days': None, 'sort': 30}]
PERMANENT_WORDS = ('永久', '買斷', '一次付費')


def _all_sales_text(app):
    """首頁、方案區、購買視窗、轉帳說明、診斷結果與解鎖卡片的文字（含收合內容）"""
    return app.page.evaluate("document.body.innerText + ' | ' + [...document.querySelectorAll('#modal, #pricing, details')].map(e=>e.textContent).join(' | ')")


def _assert_no_permanent(text):
    for w in PERMANENT_WORDS:
        assert w not in text, w


@pytest.mark.parametrize('on', [False, True])
def test_period_on_sale_never_promises_permanent(pages, on):
    app = pages(on, sb={'products': PLANS_C})
    app.page.wait_for_function("document.querySelector('[data-price]').textContent.includes('起')")
    assert app.page.inner_text('#pricing [data-price]') == 'NT$399 起'
    assert '90 天 NT$399／180 天 NT$699' in app.page.inner_text('#promoDesc')
    assert '不自動續訂' in app.page.inner_text('#planTerms') and '90 或 180 天' in app.page.inner_text('#planTerms')
    assert '要買幾天的方案' in app.page.inner_text('#planNote')
    open_buy(app)
    assert '90 天 NT$399／180 天 NT$699' in app.page.inner_text('#mPlan')
    labels = app.page.locator('#payPlans .pay-plan').all_inner_texts()
    assert len(labels) == 2 and 'NT$399' in labels[0] and 'NT$699' in labels[1]      # 永久方案不出現在選項
    if on:
        # 12/28 Lo 核准 A：開放線上付款時轉帳預設收合；先確認收合、點「改用轉帳付款」展開，再做原斷言
        assert app.page.evaluate("()=>document.querySelector('#payAlt').open") is False and app.page.is_hidden('#copyAcct')
        app.page.click('#payAltSum')
        assert app.page.evaluate("()=>document.querySelector('#payAlt').open") is True
    assert '購買的方案' in app.page.inner_text('#lineFine')                           # 轉帳回報要寫方案
    _assert_no_permanent(_all_sales_text(app))


def test_period_result_and_unlock_copy(pages):
    """診斷結果的「了解完整方案」按鈕與 Day 8 解鎖卡片：期間制上架後顯示起價與期限，不寫永久；現況維持原價文案"""
    app = pages(False, sb={'products': PLANS_C})
    app.page.wait_for_function("document.querySelector('[data-price]').textContent.includes('起')")
    src = TEST_PAGE.read_text(encoding='utf-8')
    assert 'id="resPlanBtn">了解完整方案<span data-price-paren>' in src            # 結果頁按鈕用即時價格
    assert '<span class="price-big" data-price>' in src and 'data-terms>' in src    # 解鎖卡片用即時價格與期限
    app.page.evaluate("""()=>{const d=document.createElement('div');d.id='probe';
      d.innerHTML='<button>了解完整方案<span data-price-paren></span></button><span class=pb data-price></span><span class=pt data-terms></span>';
      document.body.appendChild(d);window.__t.refreshPrices()}""")
    assert app.page.inner_text('#probe button') == '了解完整方案（NT$399 起）'
    assert app.page.inner_text('#probe .pb') == 'NT$399 起'
    assert app.page.inner_text('#probe .pt') == '90 天／180 天・一次付款・不自動續訂'
    _assert_no_permanent(app.page.inner_text('#probe'))
    legacy = pages(False)
    legacy.page.evaluate("""()=>{const d=document.createElement('div');d.id='probe';
      d.innerHTML='<button>了解完整方案<span data-price-paren></span></button><span class=pt data-terms></span>';
      document.body.appendChild(d);window.__t.refreshPrices()}""")
    assert legacy.page.inner_text('#probe button') == '了解完整方案（NT$499）'
    assert legacy.page.inner_text('#probe .pt') == '一次付費・沒有自動續訂'


def test_period_start_and_products_fail_neutral_and_blocks_checkout(pages):
    """正式啟用後（SALE_START=period）讀不到商品：不顯示價格、不寫永久，也不能線上建單"""
    app = pages(True, sb={'fail': ['products']}, sale_start='period')
    app.page.wait_for_function("document.querySelector('#promoDesc').textContent.includes('讀不到')")
    assert app.page.inner_text('#pricing [data-price]') == '完整方案'
    _assert_no_permanent(_all_sales_text(app))
    app.page.click('#planBuyBtn')
    app.page.wait_for_selector('#modal:not([hidden])')
    assert '讀不到' in app.page.inner_text('#mPlan')
    assert app.page.is_disabled('#payOnlineBtn')
    app.page.evaluate("document.querySelector('#payOnlineBtn').disabled=false")
    app.page.check('#payAgree')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_timeout(300)
    assert app.calls == [] and app.posted == []


def test_period_start_while_loading_no_permanent_no_checkout(pages):
    """商品還沒讀到（很慢）：起始文案不寫永久、不能建單；讀到後才顯示價格"""
    app = pages(True, sb={'products': PLANS_C, 'productsDelay': 2500}, sale_start='period')
    assert '載入中' in app.page.inner_text('#promoDesc')
    _assert_no_permanent(_all_sales_text(app))
    app.page.click('#planBuyBtn')
    app.page.wait_for_selector('#modal:not([hidden])')
    assert app.page.is_disabled('#payOnlineBtn')
    app.page.wait_for_function("document.querySelector('[data-price]').textContent==='NT$399 起'", timeout=8000)


def test_legacy_start_products_fail_keeps_current_copy_but_blocks_online_checkout(pages):
    """現況（只有永久方案）讀不到商品：文案維持現況（屬實），但線上建單要等商品確認"""
    # 12/26 setup：起始狀態預設改為 period（第一階段上架），本案例驗的是 legacy 起始，明確指定
    app = pages(True, sb={'fail': ['products']}, sale_start='legacy')
    app.page.wait_for_timeout(300)
    assert '永久使用' in app.page.inner_text('#planTerms')
    open_buy(app)
    app.page.evaluate("document.querySelector('#payOnlineBtn').disabled=false")
    app.page.click('#payOnlineBtn')
    app.page.wait_for_timeout(300)
    assert app.calls == []


def test_period_no_plan_selected_blocks_checkout(pages):
    app = pages(True, sb={'products': PLANS_C})
    app.page.wait_for_function("document.querySelector('[data-price]').textContent.includes('起')")
    open_buy(app)
    app.page.evaluate("document.querySelectorAll('#payPlans input').forEach(i=>i.checked=false)")
    app.page.click('#payOnlineBtn')
    app.page.wait_for_function("document.querySelector('#payOnlineMsg').textContent.includes('請先選擇方案')")
    assert app.calls == []


def test_period_180_plan_and_upgrade_to_180(pages):
    app = pages(True, sb={'products': PLANS_C})
    app.page.wait_for_function("document.querySelector('[data-price]').textContent.includes('起')")
    open_buy(app)
    app.page.check('#payPlans input[value="toeic_180"]')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_selector('#ecpay')
    assert app.calls[0]['body']['product'] == 'toeic_180' and app.calls[0]['body']['upgrade'] is False
    m = pages(True, sb={'paid': True, 'products': PLANS_C, 'paidRow': {'email': 'a@b.c', 'permanent': False, 'ends_at': _in_days(30)}})
    m.page.wait_for_function("document.querySelector('[data-price]').textContent.includes('起')")
    open_buy(m)
    up = m.page.locator('#payPlans input[data-upgrade="1"]')
    assert up.count() == 1 and up.get_attribute('value') == 'toeic_180'            # 只能升級到較長的方案
    up.check()
    m.page.click('#payOnlineBtn')
    m.page.wait_for_selector('#ecpay')
    assert m.calls[0]['body'] == {'back': m.calls[0]['body']['back'], 'product': 'toeic_180', 'upgrade': True}


def test_existing_permanent_member_sees_rights_in_period_mode(pages):
    app = pages(True, sb={'paid': True, 'products': PLANS_C, 'paidRow': {'email': 'a@b.c', 'permanent': True, 'ends_at': None}})
    app.page.click('#tabbar [data-tab="mine"]')                                     # 12/28 Lo 核准二-4：權益說明移到「我的」
    app.page.wait_for_selector('#permNote:not([hidden])')
    assert '永久會員' in app.page.inner_text('#permNote') and '不受方案調整影響' in app.page.inner_text('#permNote')
    assert app.page.is_hidden('#entNote') and app.page.is_hidden('#entBanner')
    open_buy(app)
    assert '永久會員，不需要購買' in app.page.inner_text('#mPlan')
    app.page.click('#payOnlineBtn')
    app.page.wait_for_timeout(300)
    assert app.calls == []
