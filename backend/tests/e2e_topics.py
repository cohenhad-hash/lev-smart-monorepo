"""Run only against an isolated local stack with a seeded course."""
import os
from uuid import UUID, uuid4

from playwright.sync_api import expect, sync_playwright


def session(browser, token):
    page = browser.new_page()
    page.goto("http://localhost:5173/")
    page.evaluate("token => sessionStorage.setItem('accessToken', token)", token)
    return page


if __name__ == "__main__":
    course = UUID(os.environ["TEST_COURSE_ID"])
    name = f"Week {uuid4().hex[:10]}"
    with sync_playwright() as pw:
        browser = pw.chromium.launch()
        teacher = session(browser, os.environ["TEST_OWNER_TOKEN"])
        student = session(browser, os.environ["TEST_STUDENT_TOKEN"])
        student.goto("http://localhost:5173/courses/mine")
        student_topics = student.get_by_role("region", name="נושאי הקורס")
        expect(student_topics).to_be_visible()
        teacher.goto(f"http://localhost:5173/courses/{course}/edit")
        teacher.get_by_text("הוסף נושא / תיקייה חדשה").click()
        teacher.get_by_label("שם הנושא").fill(name)
        teacher.locator(".course-topics button", has_text="שמירה").click()
        expect(teacher.get_by_text(name)).to_be_visible()
        expect(student_topics.get_by_text(name)).to_be_visible(timeout=10000)
        expect(student.get_by_text("הוסף נושא / תיקייה חדשה")).to_have_count(0)
        teacher.reload()
        expect(teacher.get_by_text(name)).to_be_visible()
        browser.close()
