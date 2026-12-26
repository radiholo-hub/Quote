"""指令 5（12/26）：匿名轉換追蹤欄位 vid、src。

- 每筆事件只送 name、vid（瀏覽器隨機產生的 16 位十六進位匿名代碼）、src（來源類別或網址 src／utm_source 參數）。
- 不含 Email、帳號 id、作答內容等任何個資。
- 同一個瀏覽器在主站與前測頁使用同一個 vid。
- 資料庫還沒有 vid／src 欄位（寫入失敗）時，改送只有事件名稱的紀錄。
"""
import json
import re

import pytest

from conftest import ROOT, STUB, TEST_PAGE

POS = ROOT / 'pos' / 'index.html'
OLD_INSERT = "insert:async row=>{console.log('__ins:'+(row&&row.name));return {error:null}}"
assert OLD_INSERT in STUB
# 記下完整的寫入內容；window.__EV_FAIL_EXTRA=true 時，含 vid／src 的寫入回傳錯誤（模擬資料庫還沒有這兩個欄位）
MAIN_STUB = STUB.replace(OLD_INSERT, "insert:async row=>{(window.__rows=window.__rows||[]).push(JSON.parse(JSON.stringify(row)));"
                         "return (window.__EV_FAIL_EXTRA&&(row.vid||row.src))?{error:{code:'PGRST204',message:'column'}}:{error:null}}")
POS_STUB = ("window.__rows=[];window.supabase={createClient:function(){return {from:function(t){return {"
            "insert:function(row){window.__rows.push(JSON.parse(JSON.stringify(row)));return Promise.resolve({error:null})},"
            "select:function(){return {eq:function(){return Promise.resolve({data:[],error:null})}}}}}}}};")
VID = re.compile(r'[a-f0-9]{16}')


@pytest.fixture
def ctx(browser):
    c = browser.new_context(viewport={'width': 390, 'height': 844})
    c.route('**/supabase-js@2*', lambda r: r.fulfill(status=200, content_type='application/javascript',
                                                     body=(POS_STUB if '/pos/' in (r.request.frame.url if r.request.frame else '') else 'window.__SBK={};' + MAIN_STUB)))
    yield c
    c.close()


def _rows(page, name=None, timeout=5000):
    if name:
        page.wait_for_function("(window.__rows||[]).some(r=>r.name===%s)" % json.dumps(name), timeout=timeout)
    return page.evaluate('window.__rows||[]')


def test_main_page_events_carry_only_name_vid_src(ctx):
    p = ctx.new_page()
    p.goto(TEST_PAGE.as_uri())
    rows = _rows(p, 'home_view')
    for r in rows:
        assert set(r) <= {'name', 'vid', 'src'}, r                       # 不含 Email、帳號或作答內容
        assert VID.fullmatch(r['vid']) and r['src'] == 'direct'
    assert p.evaluate("localStorage.getItem('sr_vid')") == rows[0]['vid']
    text = json.dumps(rows)
    assert 'a@b.c' not in text and '@' not in text


@pytest.mark.parametrize('query,src', [('?src=FB-Ad', 'fb_ad'), ('?utm_source=LINE', 'line'), ('?src=%3Cscript%3E', '_script_')])
def test_src_from_url_is_sanitized(ctx, query, src):
    p = ctx.new_page()
    p.goto(TEST_PAGE.as_uri() + query)
    r = _rows(p, 'home_view')[0]
    assert r['src'] == src and re.fullmatch(r'[a-z0-9_]{1,24}', r['src'])


def test_same_vid_on_main_and_pretest_pages(ctx):
    p = ctx.new_page()
    p.goto(TEST_PAGE.as_uri())
    vid = _rows(p, 'home_view')[0]['vid']
    q = ctx.new_page()
    q.goto(POS.as_uri())
    q.wait_for_function('window.__pos')
    q.click('#go')
    r = [x for x in _rows(q, 'pos_pretest_start') if x['name'] == 'pos_pretest_start'][0]
    assert r['vid'] == vid and set(r) <= {'name', 'vid', 'src'}


def test_missing_columns_falls_back_to_name_only(ctx):
    ctx.add_init_script('window.__EV_FAIL_EXTRA=true;')
    p = ctx.new_page()
    p.goto(TEST_PAGE.as_uri())
    p.wait_for_function("(window.__rows||[]).some(r=>r.name==='home_view'&&!('vid' in r))")
    rows = [r for r in _rows(p) if r['name'] == 'home_view']
    assert len(rows) == 2 and rows[0].get('vid') and rows[1] == {'name': 'home_view'}


def test_vid_kept_and_regenerated_only_when_invalid(ctx):
    ctx.add_init_script("if(!sessionStorage.getItem('seeded')){localStorage.setItem('sr_vid','not-a-valid-id');sessionStorage.setItem('seeded','1')}")
    p = ctx.new_page()
    p.goto(TEST_PAGE.as_uri())
    v = _rows(p, 'home_view')[0]['vid']
    assert VID.fullmatch(v) and v != 'not-a-valid-id'


def test_pos_result_source_carries_into_main_site_funnel(ctx):
    """前測方案卡片連到主站帶 src=pos_result：主站之後的事件（方案曝光、開啟購買視窗）都記為 pos_result，vid 不變"""
    p = ctx.new_page()
    p.goto(POS.as_uri())
    p.wait_for_function('window.__pos')
    p.click('#go')
    first = [x for x in _rows(p, 'pos_pretest_start') if x['name'] == 'pos_pretest_start'][0]
    assert first['src'] == 'direct'
    p.goto(TEST_PAGE.as_uri() + '?src=pos_result#pricing')      # 同一分頁點卡片連結的效果
    home = [x for x in _rows(p, 'home_view') if x['name'] == 'home_view'][0]
    assert home['src'] == 'pos_result' and home['vid'] == first['vid']
    p.click('#planBuyBtn')
    buy = [x for x in _rows(p, 'buy_modal_open') if x['name'] == 'buy_modal_open'][0]
    assert buy['src'] == 'pos_result' and buy['vid'] == first['vid']
    p.goto(TEST_PAGE.as_uri())                                   # 同一分頁再開（沒有參數）仍沿用 pos_result
    assert p.evaluate("sessionStorage.getItem('sr_src')") == 'pos_result'
