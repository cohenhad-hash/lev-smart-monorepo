-- US72. Requires Hadas's public.assignments and the Team 2 courses schema.
-- Apply only after review to an approved environment. No shared DB is modified by CI.
begin;
create table public.assignment_submissions (
  id uuid primary key default gen_random_uuid(),
  course_id uuid not null references public.courses(course_id) on delete cascade,
  assignment_id uuid not null references public.assignments(id) on delete cascade,
  student_id uuid not null references auth.users(id) on delete cascade,
  original_filename text not null check (char_length(original_filename) between 1 and 255),
  storage_path text not null unique,
  mime_type text not null check (mime_type in (
    'application/pdf', 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    'application/vnd.openxmlformats-officedocument.presentationml.presentation', 'image/png', 'image/jpeg')),
  size_bytes bigint not null check (size_bytes between 1 and 10000000),
  submitted_at timestamptz not null default clock_timestamp(),
  unique (assignment_id, student_id),
  check (storage_path = course_id::text || '/' || assignment_id::text || '/' || student_id::text || '/' || id::text)
);
alter table public.assignment_submissions enable row level security;
revoke all on public.assignment_submissions from public, anon, authenticated;
grant select (id, course_id, assignment_id, student_id, original_filename, mime_type, size_bytes, submitted_at)
  on public.assignment_submissions to authenticated;
grant select, insert on public.assignment_submissions to service_role;

-- Add student read rights without replacing Hadas's lecturer policies.
alter table public.assignments enable row level security;
grant select on public.assignments to authenticated;
create policy us72_assignments_student_read on public.assignments for select to authenticated
using (exists (
  select 1 from public.course_enrollments e
  join public.courses c on c.course_id = e.course_id
  where e.course_id = assignments.course_id and e.user_id = auth.uid()
    and e.role = 'student' and c.status = 'published'
));

create policy us72_submissions_student_read on public.assignment_submissions for select to authenticated
using (student_id = auth.uid() and exists (
  select 1 from public.course_enrollments e
  join public.courses c on c.course_id = e.course_id
  where e.course_id = assignment_submissions.course_id and e.user_id = auth.uid()
    and e.role = 'student' and c.status = 'published'
));
create policy us82_submissions_lecturer_read on public.assignment_submissions for select to authenticated
using (exists (select 1 from public.courses c
  where c.course_id = assignment_submissions.course_id and c.lecturer_id = auth.uid()));

-- Server-only upload. Recheck the association, enrollment and publication
-- state in the write transaction; lock the rows against concurrent revocation.
create function public.us72_validate_submission_insert() returns trigger
language plpgsql set search_path = '' as $$
begin
  perform 1
  from public.assignments a
  join public.courses c on c.course_id = a.course_id
  join public.course_enrollments e on e.course_id = c.course_id
  where a.id = new.assignment_id and a.course_id = new.course_id
    and c.status = 'published' and e.user_id = new.student_id and e.role = 'student'
  for share of a,c,e;
  if not found then
    raise insufficient_privilege using message = 'submission not permitted';
  end if;
  if not exists (select 1 from storage.objects o
    where o.bucket_id = 'assignment-submissions' and o.name = new.storage_path) then
    raise check_violation using message = 'submission object missing';
  end if;
  new.submitted_at := clock_timestamp();
  return new;
end;
$$;
create trigger us72_submission_insert_guard before insert on public.assignment_submissions
for each row execute function public.us72_validate_submission_insert();

insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('assignment-submissions','assignment-submissions',false,10000000,array[
 'application/pdf','application/vnd.openxmlformats-officedocument.wordprocessingml.document',
 'application/vnd.openxmlformats-officedocument.presentationml.presentation','image/png','image/jpeg'])
on conflict (id) do nothing;
do $$
begin
  if not exists (select 1 from storage.buckets where id='assignment-submissions'
    and public=false and file_size_limit=10000000 and allowed_mime_types @> array[
 'application/pdf','application/vnd.openxmlformats-officedocument.wordprocessingml.document',
 'application/vnd.openxmlformats-officedocument.presentationml.presentation','image/png','image/jpeg']
    and array_length(allowed_mime_types,1)=5) then
    raise exception 'Existing submission bucket configuration differs; review manually';
  end if;
end $$;
-- Keep the submission bucket private even if another permissive policy exists.
-- Lecturers see status metadata, not objects. Future downloads need a reviewed API.
create policy us72_private_submission_objects on storage.objects as restrictive
for all to anon, authenticated
using (bucket_id <> 'assignment-submissions') with check (bucket_id <> 'assignment-submissions');
commit;
