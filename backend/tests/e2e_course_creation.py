"""Run against the local development stack with Playwright installed."""
from uuid import uuid4

from playwright.sync_api import expect, sync_playwright


def check_creation(page):
    code = "QA-" + uuid4().hex[:10]
    page.goto("http://localhost:5173/courses/create")
    submit = page.locator('button[type="submit"]')
    submit.click()
    expect(page.locator("#title")).to_have_attribute("aria-invalid", "true")

    for expected in (201, 409):
        page.locator("#course_code").fill(code)
        page.locator("#title").fill("בדיקת קורס")
        page.locator("#description").fill("בדיקת יצירת קורס מקצה לקצה")
        page.locator("#semester").select_option(index=1)
        page.locator("#lecturer_id").select_option(index=1)
        page.locator("#ta_ids").select_option(index=1)
        page.locator("#syllabus_url").fill("https://example.org/course.pdf")
        with page.expect_response(
            lambda r: r.url.endswith("/api/courses") and r.request.method == "POST"
        ) as response:
            submit.click()
        assert response.value.status == expected
        if expected == 201:
            created = response.value.json()
            assert created["course_code"] == code and len(created["ta_ids"]) == 1
            expect(page.locator(".success-panel")).to_contain_text(code)
            page.get_by_role("button", name="יצירת קורס נוסף").click()
            expect(page.locator("#title")).to_have_value("")
        else:
            expect(page.locator(".error-banner")).to_contain_text("כבר קיים")
            expect(page.locator("#course_code")).to_have_value(code)


if __name__ == "__main__":
    with sync_playwright() as driver:
        browser = driver.chromium.launch()
        try:
            check_creation(browser.new_page())
        finally:
            browser.close()
