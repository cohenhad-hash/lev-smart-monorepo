"""Playwright accessibility check for the structured feedback screen (Task 330).

Requires the frontend running (default http://localhost:5173). The backend is not needed:
the API answer is simulated with page.route.

Usage:
    python backend/tests/e2e_feedback_accessibility.py
    python backend/tests/e2e_feedback_accessibility.py --base-url http://localhost:5173
"""

import argparse
import json

from playwright.sync_api import expect, sync_playwright

AREAS = {
    "good": "מה בוצע טוב",
    "fix": "מה לתקן",
    "improve": "הצעה לשיפור",
}
API_ANSWER = {
    "submission_id": "sub-1",
    "good": [{"type": "good", "criterion": "נכונות התוכן", "text": "ההגדרות נכונות."}],
    "fix": [{"type": "fix", "criterion": "בהירות והצגה", "text": "חסרות כותרות."}],
    "improve": [{"type": "improve", "criterion": "בהירות והצגה", "text": "להוסיף תרשים."}],
}


def check_three_named_areas(page, expected_texts):
    for area, title in AREAS.items():
        region = page.get_by_role("region", name=title)
        expect(region).to_be_visible()
        expect(region.get_by_role("heading", name=title)).to_be_visible()
        for text in expected_texts[area]:
            expect(region.get_by_text(text)).to_be_visible()
    icons = page.locator(".sf-icon")
    assert icons.count() == 3
    for index in range(3):
        assert icons.nth(index).get_attribute("aria-hidden") == "true"


def run(base_url: str) -> None:
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch()
        page = browser.new_page()

        # 1. Demo page: 3 areas reachable by screen readers (region + heading), icons hidden.
        page.goto(f"{base_url}/ai/feedback/demo")
        check_three_named_areas(
            page,
            {
                "good": ["ההגדרות המרכזיות נכונות ומוסברות היטב."],
                "fix": ["חסר הסבר על שלב לחיצת היד בפרוטוקול."],
                "improve": ["אפשר להוסיף תרשים קטן שמראה את סדר השלבים."],
            },
        )
        print("OK  demo: 3 named areas, icons hidden from screen readers")

        # 2. Error state is announced (role=alert) and the retry button works with the keyboard only.
        # The server is "down" until we press retry (React dev mode may call the API twice).
        server = {"down": True}

        def handle(route):
            if server["down"]:
                route.abort()
            else:
                route.fulfill(status=200, content_type="application/json", body=json.dumps(API_ANSWER))


        page.route("**/api/ai/submissions/**/feedback", handle)
        page.goto(f"{base_url}/ai/feedback/sub-1")
        alert = page.get_by_role("alert")
        expect(alert).to_contain_text("לא הצלחנו להתחבר לשרת")
        print("OK  error: announced with role=alert")

        retry = page.get_by_role("button", name="נסו שוב")
        for _ in range(30):
            if retry.evaluate("el => el === document.activeElement"):
                break
            page.keyboard.press("Tab")
        assert retry.evaluate("el => el === document.activeElement"), "retry button not reachable with Tab"
        server["down"] = False
        page.keyboard.press("Enter")
        check_three_named_areas(
            page,
            {area: [p["text"] for p in API_ANSWER[area]] for area
             in AREAS},
        )
        print("OK  keyboard: Tab + Enter on 'נסו שוב' reloads the feedback")

        # 3. Empty state (404) is announced with role=status.
        page.unroute("**/api/ai/submissions/**/feedback")
        page.route(
            "**/api/ai/submissions/**/feedback",
            lambda route: route.fulfill(status=404, content_type="application/json", body="{}"),
        )
        page.goto(f"{base_url}/ai/feedback/sub-2")
        expect(page.get_by_role("status")).to_contain_text("עדיין אין משוב")
        print("OK  empty: announced with role=status")

        browser.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--base-url", default="http://localhost:5173")
    run(parser.parse_args().base_url)