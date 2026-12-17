-- À exécuter une fois dans Supabase > SQL Editor.
-- Le registre est séparé du JSON des projets et protégé par RLS.
create table if not exists public.project_risks (
    id uuid primary key default gen_random_uuid(),
    project_id uuid not null references public.projects(id) on delete cascade,
    user_id uuid not null references auth.users(id) on delete cascade,
    title text not null,
    description text not null,
    category text not null default 'Autre',
    probability smallint not null check (probability between 1 and 3),
    impact smallint not null check (impact between 1 and 3),
    criticality smallint generated always as (probability * impact) stored,
    preventive_actions text not null default '',
    corrective_actions text not null default '',
    owner text not null default 'À définir',
    status text not null default 'open'
        check (status in ('open', 'in_progress', 'mitigated', 'resolved', 'accepted')),
    source text not null default 'manual' check (source in ('ai', 'manual')),
    created_at timestamptz not null default now(),
    updated_at timestamptz not null default now()
);

create index if not exists project_risks_user_project_idx
    on public.project_risks(user_id, project_id, created_at desc);
create index if not exists project_risks_project_criticality_idx
    on public.project_risks(project_id, criticality desc);

grant select, insert, update, delete on public.project_risks to authenticated;
alter table public.project_risks enable row level security;

drop policy if exists "Users manage their project risks" on public.project_risks;
create policy "Users manage their project risks" on public.project_risks
    for all to authenticated
    using (
        (select auth.uid()) = user_id
        and exists (
            select 1 from public.projects p
            where p.id = project_id and p.user_id = (select auth.uid())
        )
    )
    with check (
        (select auth.uid()) = user_id
        and exists (
            select 1 from public.projects p
            where p.id = project_id and p.user_id = (select auth.uid())
        )
    );

notify pgrst, 'reload schema';
