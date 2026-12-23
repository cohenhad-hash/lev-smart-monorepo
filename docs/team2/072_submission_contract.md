# US72 — Student assignment upload (Sprint 3)
## Contract agreed with US68 (Hadas)
- Existing `public.assignments`: id UUID, course_id UUID references courses(course_id), title, description, due_date timestamptz NOT NULL, attachment_path, attachment_url, created_by, created_at, updated_at. Do not recreate this table.
- GET /api/courses/{course_id}/assignments: Hadas owns the list endpoint. Student page expects an array with id, course_id, title, description, due_date. UTC ISO 8601 dates.
- POST /api/courses/{course_id}/assignments/{assignment_id}/submissions: US72, authenticated multipart field file, 201 confirmed receipt.
- GET /api/courses/{course_id}/assignments/{assignment_id}/submissions/mine: US72, authenticated own receipt or JSON null.
- GET /api/courses/{course_id}/assignments/{assignment_id}/submissions: Shulamit (US82) owns lecturer roster; US72 does not define this route.
- Receipt: id, course_id, assignment_id, original_filename, mime_type, size_bytes, submitted_at. Server assigns the student identity and timestamp. No storage path in student receipt.
- Student files: PDF, DOCX, PPTX, PNG, JPG/JPEG; **10,000,000 bytes** per US72 acceptance. Hadas's 25 MB can independently apply to lecturer attachments. Signatures checked, not malware scanning.
- One submission per assignment/student (resubmission not specified). Late submissions accepted and status uses submitted_at > due_date. This enables US82's late status.
## Real persistence
Apply backend/app/modules/submissions/migrations/001_create_assignment_submissions.sql only after review in an approved environment with Hadas's assignments already present. Creates private bucket assignment-submissions and assignment_submissions metadata with enrollment checks, owner/lecturer select RLS, a transaction-time insert guard, unique constraints, no direct client object or metadata writes. Service role remains server-only. Unknown write outcomes require receipt reload; orphan cleanup may be needed after ambiguous transport failure.
## Integration status
The isolated CI fixture creates Hadas's exact described assignments schema and a test-only GET assignments endpoint with real JWT/RLS. Actual US68 code and US82 roster are not substitutes for this fixture and must be integrated once published. No migration is applied to shared Supabase. The browser tests seed a real disposable Supabase session rather than relying on unrelated team login UI.
## Performance
Measure 20 real browser POST requests, 10 MB each with a 20 Mbps emulated upload. Require at least 19 under 5 seconds, nearest-rank p95 below 5 seconds, and a plausible minimum duration demonstrating throttling. This is an isolated controlled benchmark, not a production load certification.
