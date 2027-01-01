from importlib import import_module
import asyncio
import sys
import time
from pathlib import Path
from unittest.mock import patch

import httpx
from fastapi import FastAPI

backend_directory = str(Path(__file__).resolve().parents[1])
if backend_directory not in sys.path:
    sys.path.insert(0, backend_directory)

analytics_router = import_module(
    "app.modules.analytics_notifications.router"
).router
service_module = import_module("app.modules.analytics_notifications.service")
analytics_notifications_cache_service = import_module(
    "app.modules.analytics_notifications.service"
).analytics_notifications_cache_service
get_current_user = import_module(
    "app.modules.auth.security"
).get_current_user

app = FastAPI()
app.include_router(analytics_router)


def _load_source(student_count: int) -> dict:
    users = [
        {
            "id": f"student-{index}",
            "fullName": f"Student {index}",
            "email": f"student-{index}@example.test",
            "role": "student",
            "enrolledCourseIds": ["course-1"],
        }
        for index in range(student_count)
    ]
    assignments = [
        {
            "assignment_id": "assignment-1",
            "course_id": "course-1",
            "title": "Assignment 1",
            "due_date": "2099-12-31T23:59:59Z",
        }
    ]
    submissions = [
        {
            "student_id": f"student-{index}",
            "assignment_id": "assignment-1",
            "status": "submitted",
            "grade": 90,
        }
        for index in range(student_count)
    ]
    return {
        "users": users,
        "courses": [{"course_id": "course-1", "title": "Course 1"}],
        "assignments": assignments,
        "submissions": submissions,
    }


def test_progress_endpoint_handles_one_thousand_concurrent_students() -> None:
    request_count = 1000
    source = _load_source(request_count)
    app.dependency_overrides[get_current_user] = lambda: {
        "id": "admin",
        "role": "admin",
    }
    analytics_notifications_cache_service.clear()

    async def run_requests() -> list[tuple[int, float]]:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(
            transport=transport,
            base_url="http://testserver",
        ) as client:
            async def request(index: int) -> tuple[int, float]:
                started_at = time.perf_counter()
                response = await client.get(
                    f"/api/students/student-{index}/progress"
                )
                elapsed = time.perf_counter() - started_at
                return response.status_code, elapsed

            return await asyncio.gather(
                *(request(index) for index in range(request_count))
            )

    try:
        with patch.object(
            service_module,
            "load_dashboard_data",
            return_value=source,
        ):
            results = asyncio.run(run_requests())
    finally:
        analytics_notifications_cache_service.clear()
        app.dependency_overrides.clear()

    statuses = [status for status, _ in results]
    durations = sorted(duration for _, duration in results)
    p95 = durations[int(len(durations) * 0.95) - 1]
    maximum = durations[-1]
    server_errors = sum(status >= 500 for status in statuses)

    print(
        "progress load metrics:"
        f" requests={request_count}"
        f" p95={p95:.3f}s"
        f" max={maximum:.3f}s"
        f" 5xx={server_errors}"
    )

    assert statuses == [200] * request_count
    assert server_errors == 0
    assert p95 < 6.0
    assert maximum < 10.0
