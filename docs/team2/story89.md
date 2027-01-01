# User Story 89 — Course topics (260, 261, 262, 263, 264, 265)

Apply 089_course_topics.sql once in an approved isolated Supabase project after team2_schema.sql.
Use existing SUPABASE_URL and SUPABASE_ANON_KEY. Verify courses and course_enrollments
RLS protects ownership and membership from tampering and permits the reads in the migration.
Use a persisted course with an owner and enrolled student. The creation demo is in memory.

GET /api/courses/{course_id}/topics returns an ordered array (possibly empty) for
the owner or enrolled student. POST on the same path takes {"name":"Week 1"}
and returns 201 with id, course_id and name. Only the owner can create.
Both require a Supabase Bearer token. Expect 401 for missing credentials,
403 for forbidden operations, 404 for unavailable courses and 422 for invalid input.

Run docker compose up --build, then docker compose exec backend python -m pytest
and docker compose exec frontend node --test tests/courses.test.js tests/topics.test.js.
Use localhost:8000/docs for API checks. In separate authenticated sessions on localhost:5173,
open /courses/{course_id}/edit and /courses/mine. Add a topic and reload the editor.
Student views refresh about every three seconds. Check another course stays unchanged.
The app reads sessionStorage.accessToken at startup.
For Playwright with Chromium installed, set TEST_COURSE_ID, TEST_OWNER_TOKEN and
TEST_STUDENT_TOKEN locally for the isolated environment only. Run python backend/tests/e2e_topics.py.
This creates one persistent test topic. Do not commit credentials.
