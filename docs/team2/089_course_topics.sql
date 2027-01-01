-- Apply after team2_schema.sql. Existing course and enrollment policies
-- must allow members to read their course and their own enrollment.
begin;
create table public.course_topics (
    id uuid primary key default gen_random_uuid(),
    course_id uuid not null references public.courses(course_id) on delete cascade,
    name text not null check (char_length(name) between 1 and 120
        and name ~ '[^[:space:]]' and name !~ '[[:cntrl:]]'),
    created_at timestamptz not null default now()
);
create index course_topics_course_order on public.course_topics(course_id, created_at, id);
alter table public.course_topics enable row level security;
revoke all on public.course_topics from public, anon, authenticated;
grant select, insert (course_id, name) on public.course_topics to authenticated;

create policy topic_read on public.course_topics for select to authenticated using (
    exists (select 1 from public.courses c
            where c.course_id = course_topics.course_id and c.lecturer_id = (select auth.uid()))
    or exists (select 1 from public.course_enrollments e
               where e.course_id = course_topics.course_id
                 and e.user_id = (select auth.uid()) and e.role = 'student')
);
create policy topic_create on public.course_topics for insert to authenticated with check (
    exists (select 1 from public.courses c
            where c.course_id = course_topics.course_id and c.lecturer_id = (select auth.uid()))
);
commit;

