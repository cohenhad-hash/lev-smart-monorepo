# Backend module guide

Add each backend feature as a module under `app/modules/`.

Example:

```text
app/modules/tasks/
├── __init__.py
├── router.py
├── schemas.py
├── service.py
└── repository.py   # Only when database access is needed
```

Suggested implementation flow:

1. Define request/response models in `schemas.py`.
2. Add business logic in `service.py`.
3. Add database access in `repository.py` only if needed.
4. Expose endpoints from `router.py`.
5. Register the router in `app/main.py`.
6. Coordinate the endpoint and schema with the frontend feature service.
7. Add validation and error handling, then run relevant tests.

Keep the module self-contained. Do not import another module's internal service or repository directly without agreeing on a stable interface.

The `courses` module defines the course data contract in `courses/schemas.py` and uses `courses/repository.py` for Supabase reads, draft inserts, and status updates. Apply `courses/migrations/001_create_courses.sql` in the Supabase SQL editor to create the `public.courses` table with the Course.json fields and the `draft`/`published` constraint, and grant the server-only `service_role` select/insert/update access. Configure `SUPABASE_URL` and `SUPABASE_SERVICE_ROLE_KEY`; the key bypasses RLS and must never be exposed to the frontend. The backend wires the repository callbacks in `app/main.py`.

`GET /api/courses?user_id=<uuid>` returns the viewer and only courses visible to that viewer. `POST /api/courses` saves a new course as a draft; lecturers are assigned as its lecturer, while admins must provide a lecturer ID. `PATCH /api/courses/{course_id}/status` updates the status for the assigned lecturer or an admin. These endpoints use `courses/mock_users.json` as a development identity source; production must use the authenticated session user instead. Invalid input returns `422`, unauthorized users `403`, missing courses `404`, missing configuration `503`, and Supabase read/write failures `502`.

`filter_courses_for_user(user, courses)` in `courses/service.py` returns published enrolled courses to students, assigned courses (including drafts) to lecturers using `taughtCourseIds`, `lecturer_id`, or `ta_ids`, and all courses to admins. Run its unit tests from `backend/` with `python -m unittest discover -s tests`.
