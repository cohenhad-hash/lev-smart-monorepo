"""Run only on a disposable local Supabase instance and Compose stack."""
import os
import subprocess
import sys
from pathlib import Path
import secrets
from uuid import uuid4

import httpx
from playwright.sync_api import expect, sync_playwright

API = "http://localhost:8000"
WEB = "http://localhost:5173"
LOCAL = "http://127.0.0.1:54321"


def user():
    credentials = {"email": f"{uuid4().hex}@example.com", "password": secrets.token_urlsafe(24)}
    response = httpx.post(f"{LOCAL}/auth/v1/signup", json=credentials,
                          headers={"apikey": os.environ["ANON_KEY"]})
    response.raise_for_status()
    data = response.json()
    return data["user"]["id"], data["access_token"]


def run(browser):
    owner, instructor = user()
    student, learner = user()
    _, outsider = user()
    course, other = str(uuid4()), str(uuid4())
    admin = os.environ["SERVICE_ROLE_KEY"]
    headers = {"apikey": admin, "Authorization": f"Bearer {admin}"}
    with httpx.Client(base_url=LOCAL + "/rest/v1/", headers=headers) as db:
        db.post("courses", json=[
            dict(course_id=course, course_code="DB", title="מסדי נתונים", lecturer_id=owner, status="published", description="intro", semester="A", syllabus_url="", created_at="2026-01-01T00:00:00Z"),
            dict(course_id=other, course_code="OS", title="מערכות הפעלה", lecturer_id=owner, status="published", description="intro", semester="A", syllabus_url="", created_at="2026-01-01T00:00:00Z"),
        ]).raise_for_status()
        db.post("users", json={"id": owner, "fullName": "Demo Lecturer",
                               "email": "teacher@example.com", "role": "lecturer"}).raise_for_status()
        db.post("course_enrollments", json=dict(course_id=course, user_id=student,
                                               role="student")).raise_for_status()
        path = f"/api/courses/{course}/topics"
        auth = {"Authorization": f"Bearer {instructor}"}
        viewer = {"Authorization": f"Bearer {learner}"}
        assert httpx.get(API + path).status_code == 401
        assert httpx.get(API + path, headers=auth).json() == []
        assert httpx.post(API + path, headers=auth, json={"name": "  "}).status_code == 422
        assert httpx.post(API + path, headers=viewer, json={"name": "X"}).status_code == 403
        # Course RLS conceals non-enrolled courses from the authenticated
        # client. The service therefore cannot distinguish an existing hidden
        # course from a nonexistent one, and deliberately returns 404.
        # A visible course with insufficient write permissions still returns 403.
        hidden = httpx.get(API + path, headers={"Authorization": f"Bearer {outsider}"})
        missing = httpx.get(API + f"/api/courses/{uuid4()}/topics",
                            headers={"Authorization": f"Bearer {outsider}"})
        unrelated = httpx.get(API + f"/api/courses/{other}/topics", headers=viewer)
        assert hidden.status_code == missing.status_code == unrelated.status_code == 404, (
            hidden.status_code, missing.status_code, unrelated.status_code
        )
        assert hidden.json() == missing.json() == unrelated.json()
        # Verify direct database concealment as well, rather than accepting an
        # arbitrary API denial response.
        direct_outsider = {"apikey": os.environ["ANON_KEY"], "Authorization": f"Bearer {outsider}"}
        visible = db.get("courses", headers=direct_outsider, params={"course_id": f"eq.{course}"})
        assert visible.status_code == 200 and visible.json() == []
        print("PASS: topic authorization, invisible courses and missing courses are indistinguishable", flush=True)

        os.environ.update(TEST_COURSE_ID=course, TEST_OWNER_TOKEN=instructor,
                          TEST_STUDENT_TOKEN=learner)
        subprocess.run([sys.executable, str(Path(__file__).with_name("e2e_topics.py"))], check=True)
        topics = db.get("course_topics", params={"select": "course_id,name"}).json()
        assert len(topics) == 1 and topics[0]["course_id"] == course
        assert topics[0]["name"].startswith("Week ")
        direct = {"apikey": os.environ["ANON_KEY"], **viewer}
        assert db.post("course_topics", headers=direct, json={"course_id": course, "name": "X"}).status_code == 403
        direct["Authorization"] = f"Bearer {outsider}"
        assert db.get("course_topics", headers=direct).json() == []
        assert httpx.get(API + f"/api/courses/{other}/topics", headers=auth).json() == []
        print("PASS: lecturer UI, student live refresh, isolation, persistence, RLS and API")

        docs = browser.new_page()
        docs.goto(API + "/docs")
        endpoint = docs.locator(".opblock-get").filter(has_text="/api/courses/{course_id}/topics")
        endpoint.locator(".opblock-summary").click(timeout=15000)
        endpoint.get_by_role("button", name="Try it out").click()
        endpoint.locator("input").first.fill(course)
        with docs.expect_response(lambda response: response.url == API + path) as result:
            endpoint.get_by_role("button", name="Execute").click()
        assert result.value.status == 401
        print("PASS: Swagger anonymous request rejected")

        editor = browser.new_page()
        editor.goto(WEB)
        editor.evaluate("value => sessionStorage.setItem('accessToken', value)", instructor)
        editor.goto(f"{WEB}/courses/{course}/edit")
        editor.locator("#title").fill("Database Systems")
        with editor.expect_response(lambda r: r.request.method == "PUT") as update:
            editor.get_by_role("button", name="שמירת שינויים").click()
        assert update.value.status == 200, update.value.status
        editor.reload()
        expect(editor.locator("#title")).to_have_value("Database Systems")
        expect(editor.locator(".course-topics li")).to_have_count(1)
        print("PASS: course editing preserves the topic")


if __name__ == "__main__":
    with sync_playwright() as driver:
        chromium = driver.chromium.launch()
        try:
            run(chromium)
        finally:
            chromium.close()

