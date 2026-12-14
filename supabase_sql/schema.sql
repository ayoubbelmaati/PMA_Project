-- À exécuter une fois dans Supabase > SQL Editor.
create table if not exists public.projects (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
 name text not null, objective text not null default '', context text not null default '', starts_on date,
 duration_days integer, budget numeric, team jsonb not null default '[]'::jsonb,
 deliverables jsonb not null default '[]'::jsonb, constraints text not null default '',
 risks jsonb not null default '[]'::jsonb, plan jsonb, created_at timestamptz not null default now(),
 updated_at timestamptz not null default now()
);
create table if not exists public.conversations (
 id uuid primary key default gen_random_uuid(), user_id uuid not null references auth.users(id) on delete cascade,
 project_id uuid references public.projects(id) on delete set null, title text not null,
 created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists public.messages (
 id bigint generated always as identity primary key,
 conversation_id uuid not null references public.conversations(id) on delete cascade,
 user_id uuid not null references auth.users(id) on delete cascade,
 role text not null check (role in ('user','assistant')), content text not null,
 sources jsonb not null default '[]'::jsonb, created_at timestamptz not null default now()
);
create index if not exists projects_user_updated_idx on public.projects(user_id,updated_at desc);
create index if not exists conversations_user_updated_idx on public.conversations(user_id,updated_at desc);
create index if not exists messages_conv_created_idx on public.messages(conversation_id,created_at);
grant select,insert,update,delete on public.projects,public.conversations,public.messages to authenticated;
alter table public.projects enable row level security;
alter table public.conversations enable row level security;
alter table public.messages enable row level security;
drop policy if exists "Users manage their projects" on public.projects;
create policy "Users manage their projects" on public.projects for all to authenticated
 using ((select auth.uid())=user_id) with check ((select auth.uid())=user_id);
drop policy if exists "Users manage their conversations" on public.conversations;
create policy "Users manage their conversations" on public.conversations for all to authenticated
 using ((select auth.uid())=user_id)
 with check ((select auth.uid())=user_id and (project_id is null or exists
 (select 1 from public.projects p where p.id=project_id and p.user_id=(select auth.uid()))));
drop policy if exists "Users manage their messages" on public.messages;
create policy "Users manage their messages" on public.messages for all to authenticated
 using ((select auth.uid())=user_id)
 with check ((select auth.uid())=user_id and exists
 (select 1 from public.conversations c where c.id=conversation_id and c.user_id=(select auth.uid())));
create or replace function public.touch_conversation_updated_at()
returns trigger language plpgsql security definer set search_path=public as $$
begin
 update public.conversations set updated_at=now() where id=new.conversation_id and user_id=new.user_id;
 return new;
end; $$;
revoke all on function public.touch_conversation_updated_at() from public,anon,authenticated;
drop trigger if exists messages_touch_conversation on public.messages;
create trigger messages_touch_conversation after insert on public.messages
 for each row execute function public.touch_conversation_updated_at();

