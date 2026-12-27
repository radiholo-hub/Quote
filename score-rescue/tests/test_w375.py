"""375px 手機寬度（12/27 補做驗收，自動測試）：主要畫面沒有橫向捲動、按鈕沒有超出畫面。
設定 SR_SHOTS 時另外存截圖（測試用的假資料，不含正式題目或會員資料）。"""
import os
import pathlib

import pytest

from test_isolation_member_ui import A, LB_PLANS, mark, _iso
from test_phase4_fixes import opn, paid_sbk, ready, GATE2, open_pos  # noqa: F401

W = 375
OUT = os.environ.get('SR_SHOTS')

OVERFLOW = """()=>{const w=document.documentElement.clientWidth;const bad=[...document.querySelectorAll('button,a.btn,.btn,input,select')]
  .filter(e=>{const r=e.getBoundingClientRect();return r.width>0&&r.height>0&&getComputedStyle(e).visibility!=='hidden'&&(r.right>w+1||r.left<-1)}).map(e=>(e.textContent||e.id||e.className).trim().slice(0,30));
  return {sw:document.documentElement.scrollWidth,w:w,bad:bad}}"""


def check(p, name):
    r = p.evaluate(OVERFLOW)
    if OUT:
        pathlib.Path(OUT).mkdir(parents=True, exist_ok=True)
        p.screenshot(path=os.path.join(OUT, 'w375-%s.png' % name), full_page=True)
    assert r['sw'] <= r['w'] + 1, (name, r)
    assert not r['bad'], (name, r['bad'])


def test_375_member_home_plan_exam(opn):
    p = opn(paid_sbk(), width=W)
    ready(p)
    check(p, 'paid-home')
    mark(p, [1, 2])
    p.evaluate("()=>{__t.renderPlan();__t.show('plan')}")
    check(p, 'paid-plan')
    p.evaluate("()=>__t.examStartScreen(2)")
    check(p, 'exam2-start')
    p.evaluate("()=>__t.examBegin(2)")
    p.wait_for_selector('#view-exam:not([hidden])')
    check(p, 'exam2-question')


@pytest.mark.parametrize('kind', ['soon5', 'expired', 'refunded', 'free'])
def test_375_member_states(opn, kind):
    sbk = {'user': A, 'products': LB_PLANS}
    if kind == 'soon5':
        sbk.update(paidUsers=['1'], paidRow={'email': 'a@b.c', 'permanent': False, 'ends_at': _iso(5)})
    elif kind == 'expired':
        sbk.update(paid=False, ents=[{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(-3), 'revoked_at': None, 'revoke_reason': None}])
    elif kind == 'refunded':
        sbk.update(paid=False, ents=[{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(80), 'revoked_at': _iso(-1), 'revoke_reason': 'refund:X1'}])
    else:
        sbk.update(paid=False)
    p = opn(sbk, width=W)
    p.wait_for_timeout(500)
    check(p, 'home-' + kind)


def test_375_guest_adopt_box(opn):
    p = opn({'user': None}, width=W)
    mark(p, [1])
    p.evaluate("u=>{window.__SBK.user=u;window.__sbEmit('SIGNED_IN',{user:u})}", {'email': 'c@b.c', 'id': '3'})
    p.wait_for_selector('#adoptBox:not([hidden])')
    check(p, 'adopt-box')


@pytest.mark.parametrize('page', ['l4.html', 'final.html'])
def test_375_lesson_refunded(open_pos, page):
    p = open_pos(page, [{'family': 'toeic', 'kind': 'period', 'ends_at': _iso(80), 'revoked_at': _iso(-1), 'revoke_reason': 'refund:X1'}])
    p.set_viewport_size({'width': W, 'height': 812})
    p.wait_for_selector('[data-past="refunded"]')
    check(p, 'lesson-refunded-' + page.split('.')[0])
