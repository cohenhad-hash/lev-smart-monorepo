# Story 86 — enrolled students reading published course materials (272–277)

All endpoints below use GET under /api/courses/{course_id}/materials and require
a Supabase bearer token. The server checks course_enrollments.user_id and role
student, and requires courses.status = published (case insensitive).
Course IDs use courses.id as in the current Oriya branch.

- Base path: newest first, with id, title, original_filename, folder_id, mime_type,
  size_bytes and created_at. A null folder_id is the course root.
- /folders: course_folders(id, name, course_id). Existing Story 89 topics are
  retained separately in the student UI and deduplicated by ID.
- /{material_id}: a single course-scoped record.
- /{material_id}/file: inline PDF, PNG, JPEG or plain text with matching MIME.
  Add ?download=true for an attachment with the original filename.

401: missing or invalid token. 403: no student enrollment or unpublished course.
404: absent or foreign material. 415: download-only format. 422: invalid UUID.

The backend defaults to the private course-materials bucket. Override with
COURSE_MATERIALS_BUCKET for isolated tests. Keys follow
courseUUID/(folderUUID or root)/UUID-sanitizedName. Supabase signs the path
for 60 seconds with the caller JWT and anon key. The server fetches the bytes
itself and never returns the signature or object path to the browser.
Reads currently buffer each file. Confirm upload limits and SELECT policies
for the student role before deploying. Do not use a service-role key in the app.

## Verification

The story86 workflow adapts the old schema on an ephemeral local Supabase
instance only. It is not a migration for a shared database. For a team demo
run docker compose up --build with approved development settings, then sign
in as a student and open http://localhost:5173/courses/mine.
Check a lecturer upload both at root and in a folder against its original
filename, size, date and downloaded bytes. Verify the actual Story 79 schema,
folder columns and policies before release.
