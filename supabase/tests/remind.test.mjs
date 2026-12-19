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
