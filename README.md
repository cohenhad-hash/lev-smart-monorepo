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

## URLs
- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

## Authentication
`POST /api/auth/login` accepts `{"email": "...", "password": "..."}` and returns
the authenticated user's `id` and `email`. Invalid credentials return `401`
with a generic message. Password verification is handled by Supabase Auth;
authentication tokens and password hashes are not included in the response.

## Stop
docker compose down
