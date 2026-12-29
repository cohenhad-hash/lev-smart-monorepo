"""US86 real upload-to-student flow, only on disposable Supabase in GitHub Actions."""
import io
import os
from uuid import uuid4

import httpx
from docx import Document
from pptx import Presentation
from playwright.sync_api import expect, sync_playwright

from check_topics_stack import API, WEB, LOCAL, user

def authenticate(page, token):
    page.goto(WEB)
    page.evaluate("value => sessionStorage.setItem('accessToken', value)", token)

def run():
    assert LOCAL == "http://127.0.0.1:54321" and os.getenv("GITHUB_ACTIONS") == "true"
    student, token = user()
    owner, teacher_token = user()
    _, stranger_token = user()
    course, other, folder, foreign_folder = [str(uuid4()) for _ in range(4)]
    admin = os.environ["SERVICE_ROLE_KEY"]
    headers = {"apikey": admin, "Authorization": f"Bearer {admin}"}
    viewer = {"Authorization": f"Bearer {token}"}
    instructor = {"Authorization": f"Bearer {teacher_token}"}
    outsider = {"Authorization": f"Bearer {stranger_token}"}
    anon = {"apikey": os.environ["ANON_KEY"]}
    path = f"{API}/api/courses/{course}/materials"

    with httpx.Client(base_url=LOCAL, headers=headers, timeout=20) as db, sync_playwright() as pw:
        for cid in (course, other):
            db.post("/rest/v1/courses", json=dict(course_id=cid, title="US86 Test", status="published",
                    course_code=cid[:5], lecturer_id=owner, description="Test", semester="A",
                    syllabus_url="", created_at="2026-01-01T00:00:00Z")).raise_for_status()
        db.post("/rest/v1/users", json=dict(id=owner, fullName="Lecturer", email="lecturer@example.com",
                role="lecturer")).raise_for_status()
        db.post("/rest/v1/course_enrollments", json=dict(course_id=course, user_id=student,
                role="student")).raise_for_status()
        for fid,cid in ((folder,course),(foreign_folder,other)):
            db.post("/rest/v1/course_folders", json=dict(id=fid, course_id=cid,
                    name="Week 1")).raise_for_status()
        assert httpx.post(LOCAL + "/rest/v1/course_enrollments", headers=anon | viewer,
            json=dict(course_id=other,user_id=student,role="student")).status_code == 403
        assert httpx.get(path,headers=viewer).json() == []
        assert httpx.get(path,headers=outsider).status_code == 403
        assert httpx.get(path).status_code == 401
        assert httpx.get(path,headers={"Authorization":"Bearer invalid"}).status_code == 401
        assert httpx.get(path + "/folders",headers=viewer).json()[0]["id"] == folder
        browser = pw.chromium.launch()
        teacher = browser.new_page()
        learner = browser.new_page(accept_downloads=True)
        authenticate(teacher, teacher_token)
        authenticate(learner, token)
        teacher.goto(f"{WEB}/courses/{course}/edit")
        learner.goto(f"{WEB}/courses/mine")
        section = learner.locator(f'[data-course-id="{course}"]')
        expect(section.get_by_text("עדיין אין חומרי לימוד בקורס.")).to_be_visible()
        fixture = browser.new_page()
        fixture.set_content("<h2>Course notes</h2>")
        png, pdf, jpeg = fixture.screenshot(), fixture.pdf(), fixture.screenshot(type="jpeg")
        title, filename = "Uploaded lesson", "lesson.png"
        upload_form = teacher.locator(".course-material-upload")
        upload_form.get_by_label("כותרת החומר").fill(title)
        upload_form.locator('input[type="file"]').set_input_files(
            {"name": filename, "mimeType": "image/png", "buffer": png})
        with teacher.expect_response(lambda r: r.url == path and r.request.method == "POST") as uploaded:
            upload_form.get_by_role("button", name="העלאת חומר").click()
        assert uploaded.value.status == 201, uploaded.value.text()
        item = uploaded.value.json()
        assert item["original_filename"] == filename and item["folder_id"] is None and item["size_bytes"] == len(png)
        expect(upload_form.get_by_text("החומר נשמר בהצלחה.")).to_be_visible()
        expect(section.get_by_text(title, exact=True)).to_be_visible(timeout=15000)
        entry = section.locator("li").filter(has_text=title)
        entry.get_by_role("button", name="צפייה", exact=True).click()
        expect(section.locator("iframe")).to_be_visible()
        actual = learner.evaluate("async () => Array.from(new Uint8Array(await (await fetch(document.querySelector('iframe').src)).arrayBuffer()))")
        assert bytes(actual) == png
        with learner.expect_download() as download:
            entry.get_by_role("button", name="הורדה", exact=True).click()
        assert download.value.suggested_filename == filename
        assert download.value.path().read_bytes() == png
        print("PASS: actual lecturer upload UI to private Storage, live student UI preview and download", flush=True)

        def api_upload(name, mime, content, *, folder_id=None, auth=instructor, endpoint=path):
            fields = {"title": name}
            if folder_id:
                fields["folder_id"] = folder_id
            return httpx.post(endpoint, headers=auth, data=fields, files={"file": (name, content, mime)}, timeout=45)
        doc = Document()
        doc.add_paragraph("Course notes")
        word = io.BytesIO()
        doc.save(word)
        slides = io.BytesIO()
        Presentation().save(slides)
        formats = [
            ("notes.pdf", "application/pdf", pdf, True),
            ("notes.jpeg", "image/jpeg", jpeg, True),
            ("notes.docx", "application/vnd.openxmlformats-officedocument.wordprocessingml.document", word.getvalue(), False),
            ("notes.pptx", "application/vnd.openxmlformats-officedocument.presentationml.presentation", slides.getvalue(), False),
        ]
        for name,mime,content,preview in formats:
            material = api_upload(name,mime,content,folder_id=folder).raise_for_status().json()
            assert material["folder_id"] == folder and material["original_filename"] == name
            endpoint = f"{path}/{material['id']}/file"
            response = httpx.get(endpoint,headers=viewer)
            assert response.status_code == (200 if preview else 415)
            if preview:
                assert response.content == content and response.headers["content-type"].startswith(mime)
            attachment = httpx.get(endpoint + "?download=true",headers=viewer).raise_for_status()
            assert attachment.content == content and attachment.headers["cache-control"] == "private, no-store"
            assert attachment.headers["content-disposition"].startswith("attachment")
        expect(section.locator("details").filter(has_text="notes.pdf").locator("summary")).to_contain_text("Week 1",timeout=15000)
        assert api_upload("x.png","image/png",png,auth=viewer).status_code == 403
        assert api_upload("x.png","image/png",png,folder_id=foreign_folder).status_code == 400
        assert api_upload("x.html","text/html",b"<html/>").status_code == 400
        assert api_upload("x.pdf","application/pdf",b"").status_code == 400
        assert api_upload("x.pdf","image/png",png).status_code == 400
        assert api_upload("big.pdf","application/pdf",b"X"*(25*1024*1024+1)).status_code == 413
        foreign = api_upload("foreign.png","image/png",png,endpoint=f"{API}/api/courses/{other}/materials").raise_for_status().json()
        item_id = item["id"]
        file = f"{path}/{item_id}/file"
        obj = f"{LOCAL}/storage/v1/object/authenticated/course-materials/{item['storage_path']}"
        rows = httpx.get(path,headers=viewer).raise_for_status().json()
        assert len(rows) == 5 and all("storage_path" not in row and row["created_at"] for row in rows)
        assert httpx.get(f"{path}/{foreign['id']}/file",headers=viewer).status_code == 404
        assert httpx.get(f"{path}/invalid/file",headers=viewer).status_code == 422
        assert httpx.get(file,headers=outsider).status_code == 403
        assert httpx.get(obj,headers=anon | outsider).status_code in (400,401,403,404)
        assert httpx.get(obj.replace("/authenticated/","/public/")).status_code in (400,401,403,404)
        assert httpx.get(obj,headers=anon).status_code in (400,401,403,404)
        direct = LOCAL + "/rest/v1/course_materials?select=id"
        assert httpx.get(direct,headers=anon | outsider).json() == []
        assert len(httpx.get(direct,headers=anon | viewer).json()) == 5
        print("PASS: actual upload formats, folder/root, unsupported/mismatch/oversize, exact bytes and RLS",flush=True)
        course_filter={"course_id":"eq."+course}
        db.patch("/rest/v1/courses",params=course_filter,json={"status":"draft"}).raise_for_status()
        for endpoint in (path,path+"/folders",file):
            assert httpx.get(endpoint,headers=viewer).status_code == 403
        assert httpx.get(direct,headers=anon | viewer).json() == []
        assert httpx.get(obj,headers=anon | viewer).status_code in (400,401,403,404)
        db.patch("/rest/v1/courses",params=course_filter,json={"status":"published"}).raise_for_status()
        assert httpx.get(file,headers=viewer).content == png
        db.delete("/rest/v1/course_enrollments",params={"course_id":"eq."+course,"user_id":"eq."+student}).raise_for_status()
        for endpoint in (path,path+"/folders",file):
            assert httpx.get(endpoint,headers=viewer).status_code == 403
        assert httpx.get(direct,headers=anon | viewer).json() == []
        assert httpx.get(obj,headers=anon | viewer).status_code in (400,401,403,404)
        browser.close()
        print("PASS: publication state, revocation, API and private object isolation",flush=True)

if __name__ == "__main__":
    run()

