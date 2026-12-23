"""Disposable integration app until Hadas publishes GET assignments.
The actual US72 POST and GET own receipt are the production routes from app.main.
This test-only list endpoint queries the real Hadas-shaped assignments table under RLS.
"""
from uuid import UUID
from fastapi import Depends
from app.main import app
from app.modules.courses.router import require_access_token, handle_course_errors
from app.modules.courses.service import get_authenticated_client

@app.get("/api/courses/{course_id}/assignments")
def list_assignments_fixture(course_id: UUID, token: str = Depends(require_access_token)):
    with handle_course_errors("Could not list assignments"):
        client, _ = get_authenticated_client(token)
        return client.table("assignments").select("id,course_id,title,description,due_date").eq(
            "course_id", str(course_id)).order("due_date").execute().data
