from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.auth.routes import router as auth_router

app = FastAPI(title="LEV Smart API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)

@app.get("/health")
def health_check():
    return {"status": "ok", "message": "LEV Smart API is running"}

from app.modules.ai_assistant.router import router as ai_router
from app.modules.auth.router import router as auth_router

app.include_router(ai_router)
app.include_router(auth_router)

