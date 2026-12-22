# Frontend feature guide

Add new UI functionality inside its own folder under `src/features/`.

Example for a feature named `tasks`:

```text
src/features/tasks/
├── components/
│   └── TaskCard.jsx
├── pages/
│   └── TasksPage.jsx
└── services/
    └── tasksService.js
```

Suggested implementation flow:

1. Build the feature page in `pages/`.
2. Put feature-only UI pieces in `components/`.
3. Put backend requests in `services/`.
4. Register the page in `src/app/App.jsx` using the existing router.
5. Reuse shared layout/components where appropriate.
6. Keep styling scoped to the feature and preserve RTL.
7. Confirm the frontend request matches the backend endpoint and schema.

Do not copy the AI Assistant implementation blindly. Follow its structure, but adapt the files to the new feature.

The home page loads courses from `GET /api/courses?user_id=<uuid>`, creates lecturer drafts through `POST /api/courses`, and changes status through `PATCH /api/courses/{course_id}/status`, all via `features/courses/services/coursesService.js`. Set `VITE_COURSE_USER_ID` in the root `.env` to an ID from the backend's mock users to load the relevant course view; Docker Compose forwards it to Vite. This mock identity is for development only and must be replaced with the authenticated session user in production. Supabase persistence requires the backend `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, and the courses migration.

Course lecturers and assigned TAs can upload course materials from the course card through `POST /api/courses/{course_id}/materials`. The upload service sends `file` and `title` as multipart form data with the Supabase access token passed to `App` as `accessToken`; the backend remains the source of truth for authorization.
