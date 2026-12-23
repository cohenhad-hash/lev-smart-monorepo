-- DISPOSABLE CI ONLY: reproduce Hadas's supplied US68 schema exactly.
-- Do NOT deploy this test fixture to the team's database.
create table public.assignments (
 id uuid primary key default gen_random_uuid(),
 course_id uuid references public.courses(course_id) on delete cascade,
 title text not null,
 description text,
 due_date timestamptz not null,
 attachment_path text,
 attachment_url text,
 created_by uuid references auth.users(id),
 created_at timestamptz default now(),
 updated_at timestamptz default now()
);
alter table public.assignments enable row level security;
grant select, insert, update, delete on public.assignments to authenticated;
grant all on public.assignments to service_role;
create policy fixture_assignment_lecturer on public.assignments for all to authenticated
using (exists (select 1 from public.courses c where c.course_id=assignments.course_id and c.lecturer_id=auth.uid()))
with check (exists (select 1 from public.courses c where c.course_id=assignments.course_id and c.lecturer_id=auth.uid()));
