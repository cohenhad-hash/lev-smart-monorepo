create table if not exists public.courses (
    course_id uuid primary key,
    course_code text not null,
    title text not null,
    description text not null,
    semester text not null,
    lecturer_id uuid not null,
    ta_ids uuid[] not null default '{}',
    syllabus_url text not null,
    created_at timestamptz not null,
    status text not null default 'draft'
);

alter table public.courses
    add column if not exists course_id uuid;

do $$
begin
    if exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'courses'
          and column_name = 'id'
    ) then
        execute 'update public.courses set course_id = id '
             || 'where course_id is null and id is not null';
    end if;

    update public.courses
    set course_id = gen_random_uuid()
    where course_id is null;
end
$$;

alter table public.courses
    alter column course_id set not null;

create unique index if not exists courses_course_id_unique
    on public.courses (course_id);

create or replace function public.sync_legacy_course_id()
returns trigger
language plpgsql
as $$
begin
    if to_jsonb(new) ? 'id' then
        new.id := new.course_id;
    end if;
    return new;
end
$$;

do $$
begin
    if exists (
        select 1
        from information_schema.columns
        where table_schema = 'public'
          and table_name = 'courses'
          and column_name = 'id'
    ) then
        execute 'alter table public.courses alter column id set default gen_random_uuid()';
        execute 'drop trigger if exists courses_sync_legacy_id on public.courses';
        execute 'create trigger courses_sync_legacy_id before insert on public.courses '
             || 'for each row execute function public.sync_legacy_course_id()';
    end if;
end
$$;

alter table public.courses
    add column if not exists status text not null default 'draft';

do $$
begin
    if not exists (
        select 1
        from pg_constraint
        where conname = 'courses_status_allowed_values'
          and conrelid = 'public.courses'::regclass
    ) then
        alter table public.courses
            add constraint courses_status_allowed_values
            check (status in ('draft', 'published'));
    end if;
end
$$;

alter table public.courses enable row level security;

create table if not exists public.course_enrollments (
    id uuid primary key default gen_random_uuid(),
    course_id uuid not null references public.courses(course_id) on delete cascade,
    user_id uuid not null,
    role text not null check (role in ('student', 'ta')),
    enrolled_at timestamptz not null default now(),
    constraint course_enrollments_course_user_unique unique (course_id, user_id)
);

alter table public.course_enrollments enable row level security;

grant select, insert, update on table public.courses to service_role;
grant select, update on table public.courses to authenticated;
grant select, insert on table public.course_enrollments to authenticated;

do $$
begin
    drop policy if exists courses_select_assigned_or_enrolled on public.courses;
    create policy courses_select_assigned_or_enrolled
        on public.courses for select to authenticated
        using (
            lecturer_id = auth.uid()
            or auth.uid() = any(ta_ids)
            or (
                status = 'published'
                and exists (
                    select 1 from public.course_enrollments enrollment
                    where enrollment.course_id = courses.course_id
                      and enrollment.user_id = auth.uid()
                      and enrollment.role = 'student'
                )
            )
        );

    if not exists (
        select 1 from pg_policies
        where schemaname = 'public'
          and tablename = 'courses'
          and policyname = 'courses_update_lecturer'
    ) then
        create policy courses_update_lecturer
            on public.courses for update to authenticated
            using (lecturer_id = auth.uid())
            with check (lecturer_id = auth.uid());
    end if;

    if not exists (
        select 1 from pg_policies
        where schemaname = 'public'
          and tablename = 'course_enrollments'
          and policyname = 'course_enrollments_select_self'
    ) then
        create policy course_enrollments_select_self
            on public.course_enrollments for select to authenticated
            using (user_id = auth.uid());
    end if;

    if not exists (
        select 1 from pg_policies
        where schemaname = 'public'
          and tablename = 'course_enrollments'
          and policyname = 'course_enrollments_insert_by_lecturer'
    ) then
        create policy course_enrollments_insert_by_lecturer
            on public.course_enrollments for insert to authenticated
            with check (
                role = 'student'
                and exists (
                    select 1 from public.courses course
                    where course.course_id = course_enrollments.course_id
                      and course.lecturer_id = auth.uid()
                )
            );
    end if;
end
$$;
