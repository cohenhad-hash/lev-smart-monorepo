-- US86: apply only to an approved environment after 001 and 002.
begin;
revoke all on public.course_folders, public.course_materials from anon, authenticated;
grant select on public.course_folders, public.course_materials to authenticated;
grant all on public.course_folders, public.course_materials to service_role;

drop policy if exists student_material_folders on public.course_folders;
create policy student_material_folders on public.course_folders for select to authenticated
using (exists (
  select 1 from public.course_enrollments e join public.courses c on c.course_id = e.course_id
  where e.course_id = course_folders.course_id and e.user_id = auth.uid()
    and e.role = 'student' and c.status = 'published'
));

drop policy if exists student_material_metadata on public.course_materials;
create policy student_material_metadata on public.course_materials for select to authenticated
using (exists (
  select 1 from public.course_enrollments e join public.courses c on c.course_id = e.course_id
  where e.course_id = course_materials.course_id and e.user_id = auth.uid()
    and e.role = 'student' and c.status = 'published'
));

-- The existing upload endpoint writes through the service role after authorization.
insert into storage.buckets (id, name, public)
values ('course-materials', 'course-materials', false)
on conflict (id) do update set public = false;

drop policy if exists student_material_objects on storage.objects;
create policy student_material_objects on storage.objects for select to authenticated
using (bucket_id = 'course-materials' and exists (
  select 1 from public.course_materials m
  where m.storage_path = objects.name and m.course_id::text = split_part(objects.name, '/', 1)
));
commit;

