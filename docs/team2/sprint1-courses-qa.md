# Sprint 1 course review — 181, 184, 199

## Contract

- Existing `App.accessToken` expects a Supabase bearer token. On startup the entry
  point reads `sessionStorage.accessToken` if provided by the host login flow.
  There is no login producer in this snapshot. No token means no demo enrollments.
- `GET /api/courses/teaching` returns the authenticated lecturer’s courses.
- `POST /api/courses/{course_id}/enrollments` accepts either `{"email":"student@example.org"}`
  or `{"user_id":"<uuid>"}`. The course owner may register an existing student.
  Success is 204. Check 401/403, unknown student (404), duplicate (409), invalid input (422).
- `GET /api/courses/mine` returns only student enrollments for the authenticated ID,
  with lecturer_name and lecturer_email (nullable if profile hidden).
- Verify Team 1 users.id matches the Supabase auth ID, emails are normalized,
  and row policies allow the required users.id, fullName, email and role lookups.
  Do not use an elevated key to bypass policies.

## Product acceptance (pending live validation)

1. Start Docker Compose in a development environment. Check /health.
2. Run `node --test frontend/tests/courses.test.js` and from backend run
   `python -m pytest tests/test_courses_creation.py tests/test_student_courses.py`.
3. With Playwright and Chromium installed, run `python backend/tests/e2e_course_creation.py`
   from the root. Confirm blank form feedback, successful 201 including TA and
   syllabus, form reset, then 409 with retained inputs. Check Hebrew RTL on mobile.
4. Creation currently uses mock staff and server memory. Restart clears those records.
   Use a separate existing Supabase course for enrollment checks.
5. As its owner, open /courses/student-picker and add student A by email.
   Retry to confirm duplicate feedback. Verify another lecturer cannot enroll.
6. On /courses/mine verify A sees title, code and lecturer details. Verify B
   and a TA without student enrollment cannot see A’s course. Sign out and
   verify no demo data. Record results and obtain product review before closure.
