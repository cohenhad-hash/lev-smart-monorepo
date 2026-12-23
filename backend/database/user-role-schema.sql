-- DRAFT: do not run before the team agrees
create table public.users (
  id uuid primary key,
  email text not null,
  "passwordHash" text not null,
  "fullName" text not null,
  role text not null
    check (role in ('user', 'student', 'lecturer', 'admin')),
  "isLocked" boolean not null default false,
  "twoFactorEnabled" boolean not null default false,
  failed_login_attempts integer not null default 0
    check (failed_login_attempts >= 0),
  "createdAt" timestamptz not null default now()
);

create unique index users_email_unique on public.users (lower(email));

-- Security log for role changes (User Story 99)
create table public.role_change_logs (
  id bigint generated always as identity primary key,
  admin_id uuid not null references public.users(id),
  target_user_id uuid not null references public.users(id),
  old_role text not null
    check (old_role in ('user', 'student', 'lecturer', 'admin')),
  new_role text not null
    check (new_role in ('user', 'student', 'lecturer', 'admin')),
  changed_at timestamptz not null default now()
);

alter table public.users enable row level security;
alter table public.role_change_logs enable row level security;