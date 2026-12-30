-- 004: keep updated_at current and tighten storage object access check.
begin;

create or replace function public.set_course_materials_updated_at()
returns trigger
language plpgsql
as $$
begin
  new.updated_at = now();
  return new;
end;
$$;

drop trigger if exists trg_course_materials_updated_at on public.course_materials;
create trigger trg_course_materials_updated_at
before update on public.course_materials
for each row
execute function public.set_course_materials_updated_at();

drop policy if exists student_material_objects on storage.objects;
create policy student_material_objects on storage.objects for select to authenticated
using (
  bucket_id = 'course-materials'
  and exists (
    select 1
    from public.course_materials m
    join public.course_enrollments e on e.course_id = m.course_id
    join public.courses c on c.course_id = m.course_id
    where m.storage_path = objects.name
      and m.course_id::text = split_part(objects.name, '/', 1)
      and e.user_id = auth.uid()
      and e.role = 'student'
      and c.status = 'published'
  )
);

commit;
