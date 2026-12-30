"""Playwright E2E test for User Story 32: Opening a Chat About My Assignment (Tasks 248-253).

Tests the full live flow on http://localhost:5173/ai/evaluate:
1. Upload a real .docx assignment with a RAM/ROM error and run live AI evaluation.
2. Open the embedded submission chat drawer via "פתח צ׳אט על העבודה".
3. Verify submission context auto-loads and ask a question about the specific mistake.
4. Verify live context-aware Hebrew AI reply renders within SLA.
5. Minimize the chat to floating pill, expand it, close it, and reopen it — verifying
   conversation history is preserved across every state transition.

Usage:
    python backend/tests/e2e_submission_chat_playwright.py
"""

import argparse
import os
import tempfile
import time
from pathlib import Path

from playwright.sync_api import sync_playwright

CHAT_REPLY_SLA_SECONDS = 15.0


def create_minimal_pdf(path: Path, ascii_text: str) -> None:
    """Create a valid minimal 1-page PDF containing readable ASCII text."""
    escaped = ascii_text.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
    stream = f"BT /F1 12 Tf 50 750 Td ({escaped}) Tj ET\n".encode("ascii")
    objects = [
        b"1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n",
        b"2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n",
        b"3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>\nendobj\n",
        f"4 0 obj\n<< /Length {len(stream)} >>\nstream\n".encode("ascii") + stream + b"endstream\nendobj\n",
        b"5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj)
    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode("ascii"))
    for offset in offsets[1:]:
        out.extend(f"{offset:010d} 00000 n \n".encode("ascii"))
    out.extend(
        f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode("ascii")
    )
    path.write_bytes(bytes(out))


def run_e2e(base_url: str, screenshots_dir: Path | None) -> None:
    if screenshots_dir:
        screenshots_dir.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmp:
        hw_pdf = Path(tmp) / "ram_rom_mistake.pdf"
        create_minimal_pdf(
            hw_pdf,
            "RAM saves data permanently even after power off. ROM is volatile temporary memory.",
        )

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

            # 1. Navigate to /ai/evaluate and run live evaluation
            page.goto(f"{base_url}/ai/evaluate", wait_until="networkidle")
            page.locator("#assignment-file").set_input_files(str(hw_pdf))
            page.locator("#assignment-description").fill("הסבירו את ההבדלים המרכזיים בין RAM ל-ROM.")
            page.get_by_role("button", name="התחלת הערכה").click()
            page.locator(".results-panel").wait_for(state="visible", timeout=25000)
            print("[PASS] 1. Evaluated uploaded assignment on /ai/evaluate")

            # 2. Click "פתח צ׳אט על העבודה" button inside results panel
            open_btn = page.get_by_role("button", name="פתח צ׳אט על העבודה")
            open_btn.wait_for(state="visible", timeout=5000)
            open_btn.click()

            drawer = page.locator(".submission-chat-drawer")
            drawer.wait_for(state="visible", timeout=5000)
            page.locator(".submission-chat-context-pill", has_text="הקשר העבודה טעון").wait_for(
                state="visible", timeout=5000
            )
            assert "ram_rom_mistake.pdf" in drawer.inner_text()
            print("[PASS] 2. Chat drawer opened in RTL with assignment context loaded")

            # 3. Ask a specific question about the submitted work and check live Gemini reply
            question = "למה ירדו לי נקודות על RAM בעבודה שהגשתי?"
            page.locator("#submission-chat-input").fill(question)
            t0 = time.perf_counter()
            page.locator(".submission-chat-send").click()

            assistant_bubbles = drawer.locator(".message-assistant .message-bubble")
            assistant_bubbles.first.wait_for(state="visible", timeout=20000)
            reply_elapsed = time.perf_counter() - t0
            reply_text = assistant_bubbles.first.inner_text()
            assert len(reply_text.strip()) > 15, f"Reply unexpectedly short: {reply_text!r}"
            assert "RAM" in reply_text or "זיכרון" in reply_text, (
                f"Reply did not reference the submission topic: {reply_text!r}"
            )
            assert reply_elapsed < CHAT_REPLY_SLA_SECONDS, (
                f"Chat reply took {reply_elapsed:.2f}s (>= {CHAT_REPLY_SLA_SECONDS}s)"
            )
            print(f"[PASS] 3. Live context-aware AI reply received in {reply_elapsed:.2f}s")
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "e2e_story32_chat_open.png"), full_page=False)

            # 4. Minimize chat drawer -> verify floating pill preserves count -> expand -> history intact
            page.get_by_role("button", name="מזעור הצ'אט").click()
            pill = page.locator(".submission-chat-minimized")
            pill.wait_for(state="visible", timeout=3000)
            assert "2" in pill.inner_text()
            if screenshots_dir:
                page.screenshot(path=str(screenshots_dir / "e2e_story32_chat_minimized.png"), full_page=False)
            pill.click()
            drawer.wait_for(state="visible", timeout=3000)
            assert drawer.locator(".message-row").count() == 2
            print("[PASS] 4. Minimize and expand preserved full chat history (2 messages)")

            # 5. Close chat drawer -> reopen via "פתח צ׳אט על העבודה" -> history still intact
            page.get_by_role("button", name="סגירת הצ'אט").click()
            assert drawer.count() == 0
            page.get_by_role("button", name="פתח צ׳אט על העבודה").click()
            drawer.wait_for(state="visible", timeout=3000)
            assert drawer.locator(".message-row").count() == 2
            assert question in drawer.inner_text()
            print("[PASS] 5. Close and reopen preserved full chat history")

            browser.close()

        unexpected_errors = [
            (text, url)
            for text, url in console_errors
            if not url.endswith("/favicon.ico")
        ]
        assert not page_errors, f"Uncaught page errors: {page_errors}"
        assert not unexpected_errors, f"Unexpected console errors: {unexpected_errors}"
        print("[PASS] 6. Zero uncaught page or console errors")


def main() -> int:
    parser = argparse.ArgumentParser(description="Playwright E2E test for User Story 32 submission chat")
    parser.add_argument("--base-url", default=os.getenv("E2E_BASE_URL", "http://localhost:5173"))
    parser.add_argument("--screenshots-dir", default=None)
    args = parser.parse_args()
    run_e2e(args.base_url, Path(args.screenshots_dir) if args.screenshots_dir else None)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
