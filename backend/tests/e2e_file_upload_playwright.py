"""Playwright E2E test for File Upload, Confirmation, Replace/Delete & AI Evaluation (Tasks 125 & 126).

Requires live frontend (http://localhost:5173) and backend (http://localhost:8000).

Usage:
    python backend/tests/e2e_file_upload_playwright.py
"""

import argparse
import os
import tempfile
import time
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from playwright.sync_api import sync_playwright

CONFIRMATION_SLA_SECONDS = 2.0
EVALUATION_SLA_SECONDS = 15.0


def create_minimal_docx(path: Path, paragraph_text: str) -> None:
    """Create a valid minimal .docx archive using only the standard library."""
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" '
        'ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        "</Types>"
    )
    rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" '
        'Target="word/document.xml"/>'
        "</Relationships>"
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
        f"<w:body><w:p><w:r><w:t>{paragraph_text}</w:t></w:r></w:p></w:body>"
        "</w:document>"
    )
    with ZipFile(path, "w", compression=ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)


def run_e2e(base_url: str, screenshots_dir: Path | None) -> None:
    if screenshots_dir:
        screenshots_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        tmp_path = Path(tmp)
        v1_docx = tmp_path / "assignment_v1.docx"
        v2_docx = tmp_path / "assignment_v2.docx"
        forbidden_txt = tmp_path / "forbidden.txt"
        spoofed_pdf = tmp_path / "spoofed_extension.pdf"

        create_minimal_docx(
            v1_docx,
            "זיכרון RAM שומר נתונים באופן קבוע גם לאחר כיבוי המחשב. זיכרון ROM הוא זיכרון זמני.",
        )
        create_minimal_docx(
            v2_docx,
            "זיכרון RAM הוא זיכרון נדיף שנתוניו נמחקים בכיבוי המחשב ומשמש להרצת תוכנות פעילות. "
            "לעומת זאת, זיכרון ROM הוא זיכרון בלתי נדיף השומר הוראות אתחול קבועות.",
        )
        forbidden_txt.write_text("not allowed", encoding="utf-8")
        spoofed_pdf.write_text("MZ fake executable disguised as pdf", encoding="utf-8")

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

            # 1. Navigate & verify RTL
            page.goto(f"{base_url}/ai/evaluate", wait_until="networkidle")
            doc_dir = page.evaluate("document.documentElement.dir")
            assert doc_dir == "rtl", f"Expected RTL document dir, got {doc_dir!r}"
            print("[PASS] 1. Loaded /ai/evaluate in RTL mode")

            # 2. Upload file & verify confirmation appears in < 2s with name + size
            file_input = page.locator("#assignment-file")
            t0 = time.perf_counter()
            file_input.set_input_files(str(v1_docx))
            badge = page.locator(".upload-confirmed-badge")
            badge.wait_for(state="visible", timeout=2000)
            confirm_elapsed = time.perf_counter() - t0
            assert "הקובץ הועלה בהצלחה" in badge.inner_text()
            assert "assignment_v1.docx" in page.locator(".upload-file-name").inner_text()
            assert "KB" in page.locator(".upload-file-meta").inner_text()
            assert confirm_elapsed < CONFIRMATION_SLA_SECONDS, (
                f"Upload confirmation took {confirm_elapsed:.3f}s (>= {CONFIRMATION_SLA_SECONDS}s)"
            )
            print(f"[PASS] 2. Upload confirmation + details shown in {confirm_elapsed*1000:.1f} ms (< 2000 ms)")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "e2e_1_upload_confirmed.png"), full_page=True)

            # 3. Replace file via "החלפת קובץ" button
            with page.expect_file_chooser() as fc_info:
                page.get_by_role("button", name="החלפת קובץ").click()
            fc_info.value.set_files(str(v2_docx))
            page.locator(".upload-confirmed-badge", has_text="הקובץ הוחלף בהצלחה").wait_for(
                state="visible", timeout=2000
            )
            assert "assignment_v2.docx" in page.locator(".upload-file-name").inner_text()
            print("[PASS] 3. Replace file button updated details and showed 'הקובץ הוחלף בהצלחה'")

            # 4. Delete file via "מחיקת קובץ" button
            page.get_by_role("button", name="מחיקת קובץ").click()
            page.locator(".upload-status-deleted", has_text="הקובץ נמחק").wait_for(
                state="visible", timeout=2000
            )
            assert page.locator(".upload-file-name").count() == 0
            print("[PASS] 4. Delete file button removed file and showed 'הקובץ נמחק'")

            # 5. Security: forbidden extension rejected client-side
            file_input.set_input_files(str(forbidden_txt))
            field_error = page.locator(".field-error")
            field_error.wait_for(state="visible", timeout=2000)
            assert "סוג הקובץ לא נתמך" in field_error.inner_text()
            print("[PASS] 5. Forbidden .txt file rejected client-side with clear Hebrew error")

            # 6. Security: spoofed .pdf rejected by server on submission
            file_input.set_input_files(str(spoofed_pdf))
            page.locator("#assignment-description").fill("הסבירו את ההבדלים המרכזיים בין RAM ל-ROM.")
            page.get_by_role("button", name="התחלת הערכה").click()
            eval_error = page.locator(".evaluation-error")
            eval_error.wait_for(state="visible", timeout=5000)
            assert "valid PDF" in eval_error.inner_text() or "לא ניתן להשלים" in eval_error.inner_text()
            print("[PASS] 6. Spoofed .pdf file rejected server-side with error alert")

            # 7. Full E2E: upload valid v2 file -> confirmation -> live AI evaluation -> submission confirmation
            with page.expect_file_chooser() as fc_info:
                page.get_by_role("button", name="החלפת קובץ").click()
            fc_info.value.set_files(str(v2_docx))
            page.locator(".upload-confirmed-badge", has_text="הקובץ הוחלף בהצלחה").wait_for(
                state="visible", timeout=2000
            )

            t_eval_start = time.perf_counter()
            page.get_by_role("button", name="התחלת הערכה").click()
            sub_banner = page.locator(".submission-confirmation-banner")
            sub_banner.wait_for(state="visible", timeout=20000)
            eval_elapsed = time.perf_counter() - t_eval_start

            assert "ההגשה בוצעה בהצלחה" in sub_banner.inner_text()
            assert "assignment_v2.docx" in sub_banner.inner_text()
            assert page.locator(".results-panel").is_visible()
            assert page.locator(".criterion-result").count() == 2
            score_v1_text = page.locator(".score-ring-inner strong").inner_text()
            assert eval_elapsed < EVALUATION_SLA_SECONDS, (
                f"Live AI evaluation took {eval_elapsed:.2f}s (>= {EVALUATION_SLA_SECONDS}s)"
            )
            print(
                f"[PASS] 7. Full E2E upload + live AI evaluation succeeded in {eval_elapsed:.2f}s "
                f"(score={score_v1_text}, banner='ההגשה בוצעה בהצלחה')"
            )
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "e2e_2_submission_and_ai_result.png"), full_page=True)

            # 8. Smooth revised re-upload flow (Task 172 E2E check)
            page.get_by_role("button", name="העלאת עבודה מתוקנת").click()
            file_input.set_input_files(str(v1_docx))
            page.get_by_role("button", name="עדכון הערכה לקובץ המתוקן").click()
            page.locator(".result-status-updated", has_text="הציון והמשוב עודכנו · גרסה 2").wait_for(
                state="visible", timeout=20000
            )
            score_v2_text = page.locator(".score-ring-inner strong").inner_text()
            assert page.locator(".score-delta").is_visible()
            print(
                f"[PASS] 8. Smooth re-evaluation update succeeded (version 2 badge visible, "
                f"score {score_v1_text} -> {score_v2_text})"
            )
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "e2e_3_reupload_updated.png"), full_page=True)

            browser.close()

        # Ignore the expected 400 from step 6's intentional spoofed-PDF test and missing /favicon.ico
        unexpected_errors = [
            (text, url)
            for text, url in console_errors
            if not ("400" in text and "/api/ai/evaluate" in url) and not url.endswith("/favicon.ico")
        ]
        assert not page_errors, f"Uncaught page errors: {page_errors}"
        assert not unexpected_errors, f"Unexpected browser console errors: {unexpected_errors}"
        print("[PASS] 9. Zero uncaught page errors or unexpected console errors")


def main() -> int:
    parser = argparse.ArgumentParser(description="Playwright E2E test for file upload & AI evaluation")
    parser.add_argument("--base-url", default=os.getenv("E2E_BASE_URL", "http://localhost:5173"))
    parser.add_argument("--screenshots-dir", default=None)
    args = parser.parse_args()
    run_e2e(args.base_url, Path(args.screenshots_dir) if args.screenshots_dir else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
