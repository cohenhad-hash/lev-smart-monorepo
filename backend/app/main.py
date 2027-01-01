from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.modules.ai_assistant.explanation_router import router as explanation_router
from app.modules.ai_assistant.router import router as ai_router
from app.modules.analytics_notifications.router import router as analytics_notifications_router
from app.modules.courses.repository import (
    load_course,
    load_courses,
    persist_course_draft,
    persist_course_status,
)
from app.modules.courses.router import router as courses_router
from app.auth.routes import router as auth_router

app = FastAPI(title="LEV Smart API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Disposition"],
)

app.include_router(auth_router)

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "LEV Smart API is running"}

from app.modules.ai_assistant.router import router as ai_router
from app.modules.auth.router import router as auth_router

app.include_router(auth_router)
app.include_router(ai_router)
app.include_router(courses_router)
app.include_router(explanation_router)
from app.modules.ai_assistant.submission_chat_router import router as submission_chat_router
app.include_router(submission_chat_router)
app.include_router(analytics_notifications_router)

app.state.course_list_callback = load_courses
app.state.course_status_load_callback = load_course
app.state.course_status_persist_callback = persist_course_status
app.state.course_draft_persist_callback = persist_course_draft
from app.modules.ai_assistant.pre_evaluation_router import router as pre_evaluation_router
app.include_router(pre_evaluation_router)

from app.modules.users.router import router as users_router
app.include_router(users_router)

