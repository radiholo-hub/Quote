// node --test supabase/tests/remind.test.mjs
import test from 'node:test';
import assert from 'node:assert/strict';
import { reminderEmail, runReminders, twDate } from '../functions/_shared/remind.js';

const DUE = [
  { email: 'a@x.tw', family: 'toeic', ends_at: '2027-03-01T05:00:00Z', kind: 'd7', days_left: 7 },
  { email: 'b@x.tw', family: 'toeic', ends_at: '2027-02-28T16:30:00Z', kind: 'd1', days_left: 1 },
];

test('台灣日期：UTC 16:30 已是隔天', () => {
  assert.equal(twDate('2027-02-28T16:30:00Z'), '2027 年 3 月 1 日');
});

test('提醒信：中文、到期日、不自動扣款、紀錄保留、續購連結', () => {
  const m = reminderEmail(DUE[0]);
  assert.equal(m.subject, '【英文助攻隊】你的多益方案7 天後到期（2027 年 3 月 1 日）');
  for (const s of ['不會自動續訂、不會自動扣款', '學習紀錄', '#pricing', '@419zbhxy']) assert.ok(m.text.includes(s), s);
  assert.ok(reminderEmail(DUE[1]).subject.includes('明天到期'));
});

test('預設試跑：不寄、不記錄', async () => {
  const sent = [], logged = [];
  const out = await runReminders({ due: async () => DUE, send: async (m) => sent.push(m), log: async (r) => logged.push(r) });
  assert.equal(out.dryRun, true); assert.equal(out.items.length, 2); assert.equal(sent.length + logged.length, 0);
});

test('實寄：寄出成功才記錄；寄送失敗不記錄（下次再試）', async () => {
  const logged = [];
  const out = await runReminders({ due: async () => DUE,
    send: async (m) => { if (m.to === 'b@x.tw') throw new Error('brevo 500'); },
    log: async (r) => logged.push(r) }, { dryRun: false });
  assert.deepEqual([out.sent, out.failed], [1, 1]);
  assert.deepEqual(logged.map((r) => [r.email, r.kind]), [['a@x.tw', 'd7']]);
  assert.ok(!JSON.stringify(out).includes('b@x.tw'), '結果不含 Email');
});

test('單次上限：超過的留到下次', async () => {
  const out = await runReminders({ due: async () => DUE, send: async () => {}, log: async () => {} }, { dryRun: false, max: 1 });
  assert.deepEqual([out.sent, out.skipped], [1, 1]);
});

// ---- 12/20 第一輪審查：先登記再寄；寄送失敗可重試；寄出成功但記錄失敗不重寄 ----
// 模擬資料庫：due() 不列出已登記（sending／sent）的提醒，主鍵相同的登記會衝突
function fakeStore({ markFails = false } = {}) {
  const rows = new Map(); const sent = [];
  const k = (r) => [r.email, r.family, r.ends_at, r.kind].join('|');
  let sendFail = new Set();
  return { rows, sent, failOn: (email) => sendFail.add(email), heal: () => { sendFail = new Set(); }, deps: {
    due: async () => DUE.filter((r) => !rows.has(k(r))),
    claim: async (r) => { if (rows.has(k(r))) return false; rows.set(k(r), 'sending'); return true; },
    send: async (m) => { if (sendFail.has(m.to)) throw new Error('brevo 500'); sent.push(m.to); },
    markSent: async (r) => { if (markFails) throw new Error('db down'); rows.set(k(r), 'sent'); },
    release: async (r) => { if (rows.get(k(r)) === 'sending') rows.delete(k(r)); },
  } };
}

test('寄送失敗 → 取消登記，下次執行重試成功；成功的不會再寄', async () => {
  const st = fakeStore();
  st.failOn('b@x.tw');
  const a = await runReminders(st.deps, { dryRun: false });
  assert.deepEqual([a.sent, a.failed], [1, 1]);
  assert.deepEqual(st.sent, ['a@x.tw']);
  st.heal();
  const b = await runReminders(st.deps, { dryRun: false });
  assert.deepEqual([b.due, b.sent, b.failed], [1, 1, 0]);
  assert.deepEqual(st.sent, ['a@x.tw', 'b@x.tw']);                 // 每人剛好一封
  const c = await runReminders(st.deps, { dryRun: false });
  assert.deepEqual([c.due, c.sent], [0, 0]);
});

test('寄出成功但記錄失敗 → 登記保留，下次不重寄', async () => {
  const st = fakeStore({ markFails: true });
  const a = await runReminders(st.deps, { dryRun: false });
  assert.deepEqual([a.sent, a.sentUnmarked], [2, 2]);
  const b = await runReminders(st.deps, { dryRun: false });
  assert.deepEqual([b.due, b.sent], [0, 0]);
  assert.deepEqual(st.sent, ['a@x.tw', 'b@x.tw']);
});

test('兩個排程同時執行：已被另一個登記的提醒跳過，不重寄', async () => {
  const st = fakeStore();
  const slowDue = st.deps.due;
  const both = await Promise.all([runReminders({ ...st.deps, due: slowDue }, { dryRun: false }),
                                  runReminders({ ...st.deps, due: slowDue }, { dryRun: false })]);
  assert.equal(both[0].sent + both[1].sent, 2);
  assert.equal(both[0].claimedElsewhere + both[1].claimedElsewhere, 2);
  assert.deepEqual(st.sent.sort(), ['a@x.tw', 'b@x.tw']);
});

test('登記失敗（資料庫錯誤）→ 不寄', async () => {
  const st = fakeStore();
  const out = await runReminders({ ...st.deps, claim: async () => { throw new Error('db down'); } }, { dryRun: false });
  assert.deepEqual([out.sent, out.failed], [0, 2]); assert.deepEqual(st.sent, []);
});

test('Edge Function 使用先登記再寄的流程（claim／markSent／release）', async () => {
  const { readFile } = await import('node:fs/promises');
  const src = await readFile(new URL('../functions/entitlement-remind/index.ts', import.meta.url), 'utf8');
  for (const s of ["status: 'sending'", "error.code === '23505'", 'markSent:', 'release:', ".eq('status', 'sending')"]) assert.ok(src.includes(s), s);
  assert.ok(!/\blog:\s*async/.test(src), 'no legacy log-after-send path');
});
