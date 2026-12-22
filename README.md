# LEV Smart

Modular Monolith group project.

## Architecture
- Frontend: React + Vite
- Backend: Python + FastAPI
- Database: Supabase (external)

## Backend Modules
- Auth & Users
- Courses & Assignments
- AI Assistant
- Analytics & Notifications

## Run
docker compose up --build

## Supabase
- Apply `backend/app/modules/courses/migrations/001_create_courses.sql` and `backend/app/modules/courses/migrations/002_create_course_materials.sql` in the Supabase SQL editor.
- Create a private Storage bucket named `course-materials`. Authenticated lecturers and assigned TAs upload course files through `POST /api/courses/{course_id}/materials` (PDF, DOCX, PPTX, PNG, or JPG; maximum 25MB).
- Set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `SUPABASE_SERVICE_ROLE_KEY` in the root `.env` before starting Docker Compose. Keep the service-role key server-side; never expose it to the frontend.

## URLs
- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

## Stop
docker compose down
