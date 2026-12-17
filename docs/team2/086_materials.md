# Story 86 — student metadata (272, 274, 277)

GET /api/courses/{course_id}/materials returns a list, newest first.
GET /api/courses/{course_id}/materials/{material_id} returns one record.
Use Authorization: Bearer with a Supabase user token. Both IDs are UUIDs.
Fields: id, title, material_type, uploaded_at. No object URL or storage credentials.
Missing credentials: 401. No student enrollment: 403. Missing or foreign record: 404.
Invalid UUID: 422. An empty course returns [].

From backend run python -m unittest discover -s tests -p test_material*.py
for isolated tests. For integration, run docker compose up --build from the root
with development Supabase settings and use http://localhost:8000/docs.
Check the same file under two courses and test again after removing access in a test fixture.

Before release confirm publication rules, topic mapping, original filename, byte size,
private bucket and RLS with Story 79. The current schema has no publication flag.
Only use where every student-readable row is published. The response does not include private storage paths.

## Read-only bridge for tasks 273 and 276

GET /api/courses/{course_id}/materials/{material_id}/file?download=true
returns an attachment. Omit download for PDF, PNG, JPEG and text previews.
Both operations repeat the enrollment check and the course-scoped lookup.
The server uses the caller JWT with the anon key and does not follow redirects.
No bucket, policy or table is created. No service-role key is used.

Set COURSE_MATERIALS_BUCKET only after confirming a private development bucket,
its SELECT policy and the upload convention with Story 79. Without it file reads
return 503. The provisional file_url convention is a course UUID followed by
a slash and the object name, or its authenticated URL in that bucket.
Confirm upload size limits before deployment. Responses currently buffer the file.

## Student demo and release checks

Open http://localhost:5173/courses/mine in an authenticated student session.
The UI refreshes the list and topics. Unmapped records remain separate until
the upload schema defines topic_id and size_bytes or equivalent fields.
Check the displayed date, preview, downloaded filename and bytes against
an uploaded development fixture. Repeat with a second course and another user.
Verify direct storage and PostgREST requests reject unauthorized users, including
anonymous requests. Confirm published-only visibility before enabling real data.
SQLite tests exercise SQL predicates with an adapter, not Supabase RLS or Auth.
