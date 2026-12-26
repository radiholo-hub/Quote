-- 指令 5（12/26 Lo 核准）：轉換率追蹤。只套用到測試專案 score-rescue-test；正式專案另行核准。
-- 匿名事件表 events：沿用 score-rescue/supabase/setup.sql 的結構（測試專案原本沒有這張表，先依原結構建立），
-- 並新增兩個欄位：
--   vid  瀏覽器隨機產生的匿名代碼（16 位小寫十六進位），不含 Email、帳號或任何個資；清除瀏覽器資料就會換新。
--   src  這次造訪的來源（網址 src／utm_source 參數，或 direct、google、line 等來源類別），只允許小寫英數與底線。
-- 仍然只能新增、不能讀（沒有 select 權限與政策）；全站每分鐘最多 60 筆，超過直接丟掉（events_throttle）。
-- Supabase 套用 migration 時整份在同一個交易內，本檔不另寫 begin／commit。

create table if not exists public.events (
  id bigint generated always as identity primary key,
  name text not null check (name ~ '^[a-z0-9_]{1,40}$'),
  created_at timestamptz not null default now()
);

alter table public.events add column if not exists vid text;
alter table public.events add column if not exists src text;
alter table public.events drop constraint if exists events_vid_format;
alter table public.events add constraint events_vid_format check (vid is null or vid ~ '^[a-f0-9]{16}$');
alter table public.events drop constraint if exists events_src_format;
alter table public.events add constraint events_src_format check (src is null or src ~ '^[a-z0-9_]{1,24}$');

alter table public.events enable row level security;
drop policy if exists "events_insert" on public.events;
create policy "events_insert" on public.events
  for insert to anon, authenticated with check (true);
revoke all on public.events from anon, authenticated;
grant insert on public.events to anon, authenticated;

create or replace function public.events_throttle() returns trigger
language plpgsql security definer set search_path = public as $$
begin
  if (select count(*) from public.events where created_at > now() - interval '1 minute') >= 60 then
    return null;
  end if;
  return new;
end $$;
revoke execute on function public.events_throttle() from public, anon, authenticated;

drop trigger if exists events_throttle on public.events;
create trigger events_throttle before insert on public.events
for each row execute function public.events_throttle();

create index if not exists events_created_at_idx on public.events (created_at);
create index if not exists events_vid_idx on public.events (vid) where vid is not null;
