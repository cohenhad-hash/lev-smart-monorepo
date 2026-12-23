# US72 – proposed integration contract (Sprint 3)

Status: independent implementation only; not yet an agreed or deployed API.
Based on Azure DevOps US72 (132, 138, 151, 154, 156, 158), US68 (Hadas)
and US82 (Shulamit).

## Confirmed acceptance criteria
- An enrolled student submits a solution file for an assignment in that course.
- Server refuses unauthorized direct calls, not only unauthenticated UI.
- 10 MB max file; p95 upload/confirmation under 5 seconds on an ordinary
  network with at least 20 Mbps upload, measured with 10 MB files.
- Confirmation appears only after persistence succeeds, and the existing
  submission is visible after refresh.
- Lecturer can list all enrolled students for one assignment, including
  students with no submission. Filter/sort by submitted, not submitted, late.

## Shared decisions to agree
Hadas owns the assignments table/API. Reuse her actual assignment_id and
course_id fields, not a duplicate table. To classify lateness, US68 needs a
nullable timezone-aware due_at (null means no deadline); the lecturer may
need a due date if late status is expected. No deadline is not "late".
US72 proposes one canonical submission per assignment/student; resubmission
policy and allowed formats need team agreement. Until agreed, UI prevents
duplicate submission and uses PDF, DOCX, PPTX, PNG, JPG/JPEG as a provisional
allowlist matching the existing course materials. 10 MB is 10,000,000 bytes
(not 10 MiB); confirm if the instructor intended otherwise.

## Proposed API (not implemented or registered yet)
- GET /api/courses/{course_id}/assignments/{assignment_id}/submissions/mine
  returns the authenticated student's own submission metadata or null.
- POST same path, multipart field file, no user_id supplied by client.
  201 only after the private object and database record have been persisted.
- Receipt: id, course_id, assignment_id, original_filename, size_bytes,
  canonical mime_type, submitted_at (server timestamp with timezone).
- 401 invalid session, 403 unenrolled student or mismatched assignment/course
  (or opaque 404), 400 invalid/empty/mismatched format, 413 over 10 MB,
  409 duplicate when resubmission not enabled, 502/503 storage failure.
- The proposed adapter factory accepts a configurable endpoint and does not bind to the app.
  Parent provides the real get/submit adapter to StudentSubmission component;
  no live route or demo upload pretending to persist will be registered.

## Private persistence & authorization plan (requires agreement)
- Separate private submission storage from lecturer course materials.
- Server derives student UUID from verified authentication, validates actual
  course/assignment association and student enrollment using the real DB.
- Database row keyed by (assignment_id, student_id) as agreed; use a server
  generated random storage key and timestamp. No public URL or shared
  service-role key in browser. Set size/type from validated content.
- Enforce both authorization and RLS; students can query only own submissions,
  authorized lecturer may see roster status for owned course. No client-supplied
  student identity or submitted_at. Handle failed object/row writes, in-flight
  duplicates and orphan cleanup. Do not apply migrations to shared Supabase.
- US82 uses enrollment roster LEFT JOIN submissions ON assignment_id and
  student_id where applicable; statuses computed from trusted submitted_at and
  assignment due_at. Missing row = not_submitted, on-time/equal = submitted,
  later than deadline = submitted_late. Lecturer UI localizes labels.
- Existing application login JWT and Supabase Auth contract must be confirmed
  with the auth team before attaching a production endpoint. Do not bypass
  permission checks by using service role alone.

## Tests to run when APIs and storage are available
- Actual student login, assignment list, submit from UI, reload and confirm;
  lecturer creation and status list on US68/82, including late/non-submission.
- Unauthenticated, unrelated student, wrong assignment/course, unenrolled
  student, role confusion, duplicate, empty, boundary and mismatched file,
  storage/database failure and retry. RLS and private bucket direct requests.
- Performance: at controlled 20 Mbps (at least), run 10 MB cases with enough
  samples to measure p95 end-to-end; do not claim SLA from unit tests.
- Docker / disposable Supabase / full regression tests before PR or task close.

## Current independent modules
StudentSubmission UI accepts authenticated adapters and checks real receipt;
client validation, proposed HTTP adapter, and server validation/status/authorization guard have isolated tests.
The authorization guard consumes verified database facts only; it is not connected to queries yet. No
assignment database schema, migration, API, or live app route is invented.
