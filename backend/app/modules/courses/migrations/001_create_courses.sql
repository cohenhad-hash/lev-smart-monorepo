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

grant select, insert, update on table public.courses to service_role;
