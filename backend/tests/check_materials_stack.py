"""Only the temporary local Supabase and Docker Compose stack on a fresh runner."""
import os
from uuid import uuid4

import httpx
from playwright.sync_api import expect, sync_playwright

from check_topics_stack import API, WEB, LOCAL, user


def run():
    assert LOCAL == "http://127.0.0.1:54321" and os.getenv("GITHUB_ACTIONS") == "true"
    bucket = "course-materials"
    student, token = user()
    owner, stranger = user()
    course, other, item, foreign = [str(uuid4()) for _ in range(4)]
    admin = os.environ["SERVICE_ROLE_KEY"]
    headers = {"apikey": admin, "Authorization": f"Bearer {admin}"}
    viewer = {"Authorization": f"Bearer {token}"}
    outsider = {"Authorization": f"Bearer {stranger}"}
    anon = {"apikey": os.environ["ANON_KEY"]}
    path = f"{API}/api/courses/{course}/materials"
    file = f"{path}/{item}/file"
    folder = str(uuid4())
    key = f"{course}/{folder}/{uuid4()}-lesson.txt"
    data = b"Study offline"
    with httpx.Client(base_url=LOCAL, headers=headers, timeout=20) as db:
        for cid in [course, other]:
            db.post("/rest/v1/courses", json=dict(id=cid, title="Test", status="published", course_code=cid[:5],
                                                   lecturer_id=owner)).raise_for_status()
        db.post("/rest/v1/course_enrollments", json=dict(course_id=course, user_id=student,
                                                         role="student")).raise_for_status()
        forged = {"course_id": other, "user_id": student, "role": "student"}
        denied = httpx.post(LOCAL + "/rest/v1/course_enrollments", headers=anon | viewer, json=forged)
        assert denied.status_code == 403, denied.status_code
        assert httpx.get(LOCAL + "/rest/v1/course_enrollments?select=id",
                         headers=anon | outsider).json() == []
        for url in [path, path + "/" + item, file, file + "?download=true"]:
            assert httpx.get(url, headers={"Authorization": "Bearer invalid"}).status_code == 401
            assert httpx.get(url).status_code == 401
            assert httpx.get(url, headers=outsider).status_code == 403
        assert httpx.get(path, headers=viewer).json() == []
        assert httpx.get(file, headers=viewer).status_code == 404
        assert httpx.get(path + "/invalid/file", headers=viewer).status_code == 422
        print("PASS anonymous, outsider, empty course, missing and invalid IDs", flush=True)
        db.post("/rest/v1/course_folders", json=dict(id=folder, course_id=course, name="Week 1")).raise_for_status()
        assert httpx.get(path + "/folders", headers=viewer).json()[0]["id"] == folder
        for mid, cid in [(item, course), (foreign, other)]:
            db.post("/rest/v1/course_materials", json=dict(id=mid, course_id=cid, title="lesson.txt",
                    original_filename="lesson.txt", mime_type="text/plain", size_bytes=len(data),
                    folder_id=folder if cid == course else None, uploaded_by=owner,
                    storage_path=key if cid == course else f"{cid}/root/{uuid4()}-lesson.txt")).raise_for_status()
        rows = httpx.get(path, headers=viewer).raise_for_status().json()
        assert len(rows) == 1 and rows[0]["id"] == item and "storage_path" not in rows[0]
        assert rows[0]["folder_id"] == folder and rows[0]["original_filename"] == "lesson.txt"
        assert rows[0]["size_bytes"] == len(data) and rows[0]["created_at"]
        assert httpx.get(path + "/" + item, headers=viewer).json() == rows[0]
        assert httpx.get(file.replace(course, other), headers=viewer).status_code == 403
        assert httpx.get(file.replace(item, foreign), headers=viewer).status_code == 404
        direct = LOCAL + "/rest/v1/course_materials?select=id"
        assert httpx.get(direct, headers=anon | outsider).json() == []
        assert httpx.get(direct, headers=anon | viewer).json() == [{"id": item}]
        print("PASS metadata, course and file isolation, local table RLS", flush=True)
        db.post("/storage/v1/bucket", json={"id": bucket, "name": bucket, "public": False}).raise_for_status()
        db.post(f"/storage/v1/object/{bucket}/{key}", content=data,
                headers={"Content-Type": "text/plain"}).raise_for_status()
        obj = LOCAL + f"/storage/v1/object/authenticated/{bucket}/{key}"
        assert httpx.get(obj, headers=anon | outsider).status_code in (400, 401, 403, 404)
        assert httpx.get(obj.replace("/authenticated/", "/public/")).status_code in (400, 401, 403, 404)
        assert httpx.get(obj, headers=anon).status_code in (400, 401, 403, 404)
        orphan = f"{course}/unlisted.txt"
        db.post(f"/storage/v1/object/{bucket}/{orphan}", content=data,
                headers={"Content-Type": "text/plain"}).raise_for_status()
        assert httpx.get(obj.replace(key, orphan), headers=anon | viewer).status_code in (400, 403, 404)
        print("PASS invalid credentials, no self-enrollment, anonymous and unlisted object isolation", flush=True)
        for download, mode in [(True, "attachment"), (False, "inline")]:
            resp = httpx.get(file, params={"download": download}, headers=viewer).raise_for_status()
            assert resp.content == data and resp.headers["content-disposition"].startswith(mode)
        print("PASS private Storage, inline preview and exact download bytes", flush=True)
        with sync_playwright() as driver:
            browser = driver.chromium.launch()
            page = browser.new_page()
            page.goto(WEB)
            page.evaluate("v => sessionStorage.setItem('accessToken', v)", token)
            page.goto(WEB + "/courses/mine")
            section = page.locator(f'[data-course-id="{course}"]')
            expect(section.locator("summary").filter(has_text="Week 1")).to_be_visible()
            expect(section.get_by_text("lesson.txt", exact=True)).to_be_visible()
            section.get_by_role("button", name="צפייה", exact=True).click()
            expect(section.frame_locator("iframe").locator("body")).to_contain_text("Study offline")
            with page.expect_download() as pending:
                section.get_by_role("button", name="הורדה", exact=True).click()
            assert pending.value.suggested_filename == "lesson.txt"
            assert pending.value.path().read_bytes() == data
            fixture = browser.new_page()
            fixture.set_content("<p>Course notes</p>")
            for suffix, mime, content in [
                ("pdf", "application/pdf", fixture.pdf()),
                ("png", "image/png", fixture.screenshot()),
                ("jpg", "image/jpeg", fixture.screenshot(type="jpeg")),
                ("html", "text/html", b"<p>Only download</p>"),
            ]:
                mid = str(uuid4())
                name = "notes." + suffix
                object_path = f"{course}/root/{uuid4()}-{name}"
                db.post(f"/storage/v1/object/{bucket}/{object_path}", content=content,
                        headers={"Content-Type": mime}).raise_for_status()
                db.post("/rest/v1/course_materials", json=dict(id=mid, course_id=course, title=name,
                        uploaded_by=owner, storage_path=object_path, original_filename=name,
                        mime_type=mime, size_bytes=len(content))).raise_for_status()
                endpoint = f"{path}/{mid}/file"
                response = httpx.get(endpoint, headers=viewer)
                if suffix == "html":
                    assert response.status_code == 415
                else:
                    assert response.headers["content-type"].startswith(mime)
                    assert response.content == content
                attachment = httpx.get(endpoint + "?download=true", headers=viewer)
                assert attachment.content == content and attachment.headers["content-disposition"].startswith("attachment")
                assert attachment.headers["cache-control"] == "private, no-store"
            print("PASS PDF, PNG, JPEG preview bytes, HTML download only and no-store", flush=True)
            expect(section.locator("details").filter(has_text="notes.pdf").locator("summary")).to_contain_text("חומרי הקורס", timeout=10000)
            browser.close()
        print("PASS browser preview and download", flush=True)
        course_filter = {"id": "eq." + course}
        db.patch("/rest/v1/courses", params=course_filter, json={"status": "draft"}).raise_for_status()
        for url in [path, path + "/folders", path + "/" + item, file, file + "?download=true"]:
            assert httpx.get(url, headers=viewer).status_code == 403
        assert httpx.get(direct, headers=anon | viewer).json() == []
        assert httpx.get(obj, headers=anon | viewer).status_code in (400, 401, 403, 404)
        db.patch("/rest/v1/courses", params=course_filter, json={"status": "published"}).raise_for_status()
        assert httpx.get(file, headers=viewer).content == data
        print("PASS folder mapping, signed delivery, draft denial and republication", flush=True)
        db.patch("/rest/v1/course_enrollments", params={"course_id": "eq." + course,
                 "user_id": "eq." + student}, json={"role": "ta"}).raise_for_status()
        for url in [path, path + "/" + item, file, file + "?download=true"]:
            assert httpx.get(url, headers=viewer).status_code == 403
        assert httpx.get(direct, headers=anon | viewer).json() == []
        assert httpx.get(obj, headers=anon | viewer).status_code in (400, 401, 403, 404)
        print("PASS revoked student access", flush=True)


if __name__ == "__main__":
    run()
