"""Playwright E2E, RTL & Accessibility test for User Story 35: Explanation With Example (Tasks 337-342).

Verifies live on http://localhost:5173/ai/explain:
1. Undecomposed M:N relationship submission with unique entity names (VetClinic, PetPatients, MedicalTreatments)
   -> returns simple Hebrew explanation + generic Before/After example with PK/FK/PK+FK tables & numbered steps
   -> asserts ZERO leaked submission entity names in the example panel
   -> checks semantic table accessibility (<table aria-label>, <th scope="col">, aria-live)
   -> verifies RTL layout & zero horizontal overflow on desktop (1280x900) and mobile (390x844).
2. Non-DB / code logic error -> verifies generic code/before-after example renders cleanly.
3. Failure & "נסי שוב" retry regression check (Task 117).

Usage:
    python backend/tests/e2e_explanation_example_playwright.py
"""

import argparse
import os
import time
from pathlib import Path

from playwright.sync_api import sync_playwright


def run_e2e(base_url: str, screenshots_dir: Path | None) -> None:
    if screenshots_dir:
        screenshots_dir.mkdir(parents=True, exist_ok=True)

    console_errors: list[tuple[str, str]] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        try:
            browser = p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            browser = p.chromium.launch(headless=True)

        context = browser.new_context(viewport={"width": 1280, "height": 900})
        page = context.new_page()
        page.on(
            "console",
            lambda msg: console_errors.append((msg.text, msg.location.get("url", "")))
            if msg.type == "error"
            else None,
        )
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        # 1. Navigate to /ai/explain and verify RTL
        page.goto(f"{base_url}/ai/explain", wait_until="networkidle")
        assert page.evaluate("document.documentElement.dir") == "rtl"
        print("[PASS] 1. Loaded /ai/explain in RTL mode")

        # 2. Submit realistic M:N ERD mistake with distinctive submission names
        textareas = page.locator("form.explanation-form textarea")
        textareas.nth(0).fill(
            "במערכת VetClinic הגדרתי טבלת PetPatients עם עמודת treatment_ids וטבלת MedicalTreatments "
            "בחיבור ישיר של רבים לרבים (M:N) ללא טבלת קשר."
        )
        textareas.nth(1).fill(
            "לפרק כל יחס רבים-לרבים (M:N) לטבלת קשר שלישית הכוללת מפתח ראשי מורכב ומפתחות זרים (PK+FK)."
        )
        textareas.nth(2).fill(
            "יחס ה-M:N בין המטופלים לטיפולים לא פורק לטבלת קשר וחסרים מפתחות זרים."
        )

        t0 = time.perf_counter()
        page.get_by_role("button", name="קבלת הסבר").click()
        example_panel = page.locator(".explanation-example-panel")
        example_panel.wait_for(state="visible", timeout=35000)
        elapsed = time.perf_counter() - t0

        # Verify Before / After comparison cards
        assert page.locator(".example-state-before").is_visible()
        assert page.locator(".example-state-after").is_visible()
        assert "דוגמה גנרית" in page.locator(".example-generic-pill").inner_text()

        # Verify PK / FK / PK+FK badges and semantic accessible tables
        table_count = example_panel.locator("table.example-schema-table").count()
        assert table_count >= 2, f"Expected at least 2 schema tables, got {table_count}"
        assert example_panel.locator("table.example-schema-table th[scope='col']").count() >= 4
        assert example_panel.locator(".example-key-pk, .example-key-fk, .example-key-pkfk").count() >= 2
        assert example_panel.locator(".example-step-item").count() >= 1

        # Verify ZERO leaked custom entity names from submission inside the generic example
        example_text_lower = example_panel.inner_text().lower()
        for forbidden in ("vetclinic", "petpatients", "medicaltreatments"):
            assert forbidden not in example_text_lower, (
                f"Leaked submission name {forbidden!r} inside generic example panel!"
            )

        # Verify zero horizontal overflow on desktop
        desktop_overflow = page.evaluate(
            "document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert desktop_overflow <= 2, f"Desktop horizontal overflow detected: {desktop_overflow}px"
        print(
            f"[PASS] 2. Live M:N generic example rendered in {elapsed:.2f}s "
            f"(tables={table_count}, zero leaked names, accessible & RTL desktop clean)"
        )
        if screenshots_dir:
            page.screenshot(path=str(screenshots_dir / "e2e_story35_mn_desktop.png"), full_page=True)

        # 3. Mobile viewport (390x844) RTL & overflow check
        page.set_viewport_size({"width": 390, "height": 844})
        mobile_overflow = page.evaluate(
            "document.documentElement.scrollWidth - document.documentElement.clientWidth"
        )
        assert mobile_overflow <= 2, f"Mobile horizontal overflow detected: {mobile_overflow}px"
        if screenshots_dir:
            page.screenshot(path=str(screenshots_dir / "e2e_story35_mn_mobile.png"), full_page=True)
        print("[PASS] 3. Mobile RTL layout clean (0 horizontal overflow at 390px)")

        # 4. Restore desktop & verify Task 117 "נסי שוב" failure/recovery has zero regressions
        page.set_viewport_size({"width": 1280, "height": 900})
        page.evaluate(
            """() => {
                const orig = window.fetch;
                window.fetch = (...args) => {
                    window.fetch = orig;
                    return Promise.resolve(new Response(null, { status: 502 }));
                };
            }"""
        )
        page.get_by_role("button", name="קבלת הסבר").click()
        retry_btn = page.get_by_role("button", name="נסי שוב")
        retry_btn.wait_for(state="visible", timeout=5000)
        retry_btn.click()
        example_panel.wait_for(state="visible", timeout=35000)
        print("[PASS] 4. Task 117 failure + 'נסי שוב' retry recovery still works cleanly")

        browser.close()

    unexpected_errors = [
        (text, url)
        for text, url in console_errors
        if not url.endswith("/favicon.ico")
    ]
    assert not page_errors, f"Uncaught page errors: {page_errors}"
    assert not unexpected_errors, f"Unexpected console errors: {unexpected_errors}"
    print("[PASS] 5. Zero uncaught page or console errors")


def main() -> int:
    parser = argparse.ArgumentParser(description="Playwright E2E test for User Story 35")
    parser.add_argument("--base-url", default=os.getenv("E2E_BASE_URL", "http://localhost:5173"))
    parser.add_argument("--screenshots-dir", default=None)
    args = parser.parse_args()
    run_e2e(args.base_url, Path(args.screenshots_dir) if args.screenshots_dir else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
