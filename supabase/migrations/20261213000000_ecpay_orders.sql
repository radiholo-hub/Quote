-- 綠界訂單（一次買斷方案）。只由 Edge Function（service role）寫入；使用者只能讀自己的訂單。
create table if not exists public.orders (
  trade_no       text primary key check (trade_no ~ '^[A-Za-z0-9]{1,20}$'),
  user_id        uuid not null references auth.users(id) on delete restrict,
  email          text not null,
  plan           text not null default 'full',
  amount         integer not null check (amount > 0),
  status         text not null default 'pending' check (status in ('pending','paid','failed','amount_mismatch')),
  ecpay_trade_no text,
  rtn_code       integer,
  rtn_msg        text,
  payment_type   text,
  simulate_paid  boolean,
  notify_count   integer not null default 0,
  last_notify    jsonb,
  paid_at        timestamptz,
  granted_at     timestamptz,
  created_at     timestamptz not null default now(),
  updated_at     timestamptz not null default now()
);
create index if not exists orders_user_idx on public.orders(user_id);

alter table public.orders enable row level security;
drop policy if exists orders_select_own on public.orders;
create policy orders_select_own on public.orders for select to authenticated using (user_id = auth.uid());
-- 沒有 insert／update／delete 規則：前端無法建立或修改訂單、無法自行改金額或狀態。
revoke insert, update, delete on public.orders from anon, authenticated;
revoke all on public.orders from anon;

-- 通知次數與內容（只給 Edge Function 呼叫）
create or replace function public.orders_record_notify(p_trade_no text, p_payload jsonb)
returns void language sql security invoker set search_path = public as $$
  update public.orders set notify_count = notify_count + 1, last_notify = p_payload, updated_at = now()
  where trade_no = p_trade_no;
$$;
revoke execute on function public.orders_record_notify(text, jsonb) from public, anon, authenticated;
grant execute on function public.orders_record_notify(text, jsonb) to service_role;
