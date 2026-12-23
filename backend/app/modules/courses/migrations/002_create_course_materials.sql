create table if not exists public.course_folders (
  id uuid primary key default gen_random_uuid(),
  course_id uuid not null references public.courses(course_id) on delete cascade,
  name text not null,
  parent_folder_id uuid references public.course_folders(id) on delete cascade,
  created_at timestamptz not null default now()
);

create index if not exists idx_course_folders_course_id
  on public.course_folders (course_id);

create table if not exists public.course_materials (
  id uuid primary key default gen_random_uuid(),
  course_id uuid not null references public.courses(course_id) on delete cascade,
  folder_id uuid references public.course_folders(id) on delete set null,
  title text not null,
  original_filename text not null,
  storage_path text not null unique,
  mime_type text not null,
  size_bytes bigint not null check (size_bytes > 0),
  uploaded_by uuid not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);

create index if not exists idx_course_materials_course_folder
  on public.course_materials (course_id, folder_id);

alter table public.course_folders enable row level security;
alter table public.course_materials enable row level security;
