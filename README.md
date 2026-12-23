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

Copy `.env.example` to `.env` and configure the required values. `JWT_SECRET` must be a private value of at least 32 characters. `SUPABASE_SERVICE_ROLE_KEY` is backend-only and must never be exposed to the frontend. Keep both secrets out of source control.

## URLs
- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- API Docs: http://localhost:8000/docs
- Health: http://localhost:8000/health

## Authentication API

- `POST /auth/register` creates a user with `email`, `password` (minimum 8 characters), and `fullName`.
- Registration assigns the `user` role and returns the created user without its password hash.
- Returns `409` if the email is already registered and `503` if Supabase is unavailable or not configured.
- `POST /api/auth/login` returns a signed access token when 2FA is disabled; when 2FA is enabled, the token is returned only after `POST /api/auth/2fa/verify` succeeds.
- `PATCH /auth/role` requires `Authorization: Bearer <token>` for a database-confirmed admin. The allowed roles are `user`, `student`, `lecturer`, and `admin`.

## Stop
docker compose down
