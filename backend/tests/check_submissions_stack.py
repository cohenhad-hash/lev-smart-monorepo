"""Real Storage, DB, RLS and Chromium test in disposable CI, never shared Supabase."""
import io
import os
import time
import math
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone, timedelta
from uuid import uuid4

import httpx
from docx import Document
from pptx import Presentation
from playwright.sync_api import expect, sync_playwright
from check_topics_stack import user, API, WEB, LOCAL

BUCKET = "assignment-submissions"
LIMIT = 10_000_000
MIME = "application/pdf"


def run():
    assert LOCAL == "http://127.0.0.1:54321" and os.getenv("GITHUB_ACTIONS") == "true"
    owner, teacher = user()
    sid, student = user()
    sid2, second = user()
    tid, ta = user()
    _, outside = user()
    other_owner, other_teacher = user()
    course, other_course = str(uuid4()), str(uuid4())
    anon = {"apikey": os.environ["ANON_KEY"]}
    admin = {"apikey": os.environ["SERVICE_ROLE_KEY"], "Authorization": f"Bearer {os.environ['SERVICE_ROLE_KEY']}"}
    def bearer(token):
        return {"Authorization": "Bearer " + token}
    def headers(token):
        return anon | bearer(token)
    def route(cid, aid):
        return f"{API}/api/courses/{cid}/assignments/{aid}/submissions"
    def post(cid, aid, token, name, mime, content):
        return httpx.post(route(cid, aid), headers=bearer(token),
                          files={"file": (name, content, mime)}, timeout=60)

    with httpx.Client(base_url=LOCAL, headers=admin, timeout=30) as db, sync_playwright() as pw:
        for cid,uid in ((course,owner),(other_course,other_owner)):
            db.post("/rest/v1/courses", json=dict(course_id=cid, course_code=cid[:6],title="US72 Course",
                lecturer_id=uid,status="published",description="",semester="A",syllabus_url="",
                created_at="2026-01-01T00:00:00Z")).raise_for_status()
        db.post("/rest/v1/users", json=dict(id=owner, fullName="Lecturer", email="teacher@example.com",
                role="lecturer")).raise_for_status()
        for uid, role in ((sid,"student"),(sid2,"student"),(tid,"ta")):
            db.post("/rest/v1/course_enrollments", json=dict(course_id=course,user_id=uid,role=role)).raise_for_status()
        def assignment(title="Assignment", *, cid=course, late=False):
            aid = str(uuid4())
            due = datetime.now(timezone.utc) + timedelta(days=-1 if late else 1)
            db.post("/rest/v1/assignments", json=dict(id=aid,course_id=cid,title=title,description="Solve the task.",
               due_date=due.isoformat(), created_by=owner if cid==course else other_owner)).raise_for_status()
            return aid

        aid = assignment("US72 browser upload")
        wrong = assignment(cid=other_course)
        path = route(course,aid)
        assert httpx.get(path+"/mine").status_code == 401
        assert httpx.get(path+"/mine",headers=bearer("invalid")).status_code == 401
        for denied in (outside, teacher, ta):
            assert httpx.get(path+"/mine",headers=bearer(denied)).status_code == 403
            assert post(course,aid,denied,"x.pdf",MIME,b"%PDF-test").status_code == 403
        assert post(course,wrong,student,"x.pdf",MIME,b"%PDF-test").status_code == 403
        assert httpx.get(path+"/mine",headers=bearer(student)).json() is None

        browser = pw.chromium.launch()
        page = browser.new_page()
        page.goto(WEB)
        page.evaluate("value => sessionStorage.setItem('accessToken', value)", student)
        page.goto(WEB+"/courses/mine")
        page.get_by_role("link",name="מטלות והגשות").click()
        form = page.locator(".student-submission").filter(has_text="US72 browser upload")
        expect(form.get_by_role("button",name="הגשת מטלה")).to_be_visible()
        fixture = browser.new_page()
        fixture.set_content("<h1>US72 solution</h1>")
        pdf, png, jpeg = fixture.pdf(), fixture.screenshot(), fixture.screenshot(type="jpeg")
        fixture.close()
        form.locator('input[type="file"]').set_input_files({"name":"answer.pdf","mimeType":MIME,"buffer":pdf})
        with page.expect_response(lambda r:r.url == path and r.request.method=="POST") as response:
            form.get_by_role("button",name="הגשת מטלה").click()
        assert response.value.status == 201, response.value.text()
        receipt = response.value.json()
        assert receipt["assignment_id"] == aid and receipt["size_bytes"] == len(pdf)
        assert "storage_path" not in receipt and "student_id" not in receipt
        expect(form.get_by_text("ההגשה נשמרה בהצלחה.")).to_be_visible()
        page.reload()
        expect(page.locator(".student-submission").filter(has_text="US72 browser upload")
               .get_by_text("answer.pdf")).to_be_visible()
        assert httpx.get(path+"/mine",headers=bearer(student)).json() == receipt
        row = db.get("/rest/v1/assignment_submissions",params={"id":"eq."+receipt["id"]}).raise_for_status().json()[0]
        assert row["student_id"] == sid and row["course_id"] == course
        obj = f"/storage/v1/object/authenticated/{BUCKET}/{row['storage_path']}"
        assert db.get(obj).raise_for_status().content == pdf
        assert post(course,aid,student,"again.pdf",MIME,pdf).status_code == 409
        print("PASS: real student UI upload, private object bytes, durable receipt after reload, duplicate denied", flush=True)

        # Actual files for all accepted formats, including a late submission.
        doc = Document(); doc.add_paragraph("Answer")
        word = io.BytesIO(); doc.save(word)
        slides = io.BytesIO(); Presentation().save(slides)
        samples = [("notes.docx","application/vnd.openxmlformats-officedocument.wordprocessingml.document",word.getvalue()),
                   ("notes.pptx","application/vnd.openxmlformats-officedocument.presentationml.presentation",slides.getvalue()),
                   ("image.png","image/png",png),("image.jpg","image/jpeg",jpeg),
                   ("image.jpeg","image/jpeg",jpeg)]
        for name,mime,content in samples:
            test_id = assignment(name,late=True)
            result = post(course,test_id,student,name,mime,content).raise_for_status().json()
            saved = db.get("/rest/v1/assignment_submissions",params={"id":"eq."+result["id"]}).raise_for_status().json()[0]
            assert db.get(f"/storage/v1/object/authenticated/{BUCKET}/{saved['storage_path']}").raise_for_status().content == content
            deadline = db.get("/rest/v1/assignments",params={"id":"eq."+test_id}).raise_for_status().json()[0]["due_date"]
            assert datetime.fromisoformat(saved["submitted_at"]) > datetime.fromisoformat(deadline)
        bad_id = assignment("Invalid cases")
        for name,mime,content,status in [("x.pdf",MIME,b"",400),("x.exe","application/octet-stream",b"abc",400),
            ("x.pdf","image/png",png,400),("x.pdf",MIME,b"<html/>",400),
            ("big.pdf",MIME,b"%PDF-"+b"x"*(LIMIT-4),413)]:
            result = post(course,bad_id,student,name,mime,content)
            assert result.status_code == status,(name,result.status_code,result.text)
        assert httpx.get(route(course,bad_id)+"/mine",headers=bearer(student)).json() is None
        print("PASS: all approved formats, late state, empty/mismatched/unsupported/oversize rejected",flush=True)

        # RLS: self only; lecturer of course sees metadata; no direct student
        # insertion or object access, even when using the actual object path.
        rest = LOCAL+"/rest/v1/assignment_submissions"
        params = {"select":"id,student_id,assignment_id","assignment_id":"eq."+aid}
        assert len(httpx.get(rest,headers=headers(student),params=params).raise_for_status().json()) == 1
        assert httpx.get(rest,headers=headers(second),params=params).raise_for_status().json() == []
        assert len(httpx.get(rest,headers=headers(teacher),params=params).raise_for_status().json()) == 1
        assert httpx.get(rest,headers=headers(other_teacher),params=params).raise_for_status().json() == []
        assert httpx.get(rest,headers=headers(outside),params=params).raise_for_status().json() == []
        assert httpx.get(rest,headers=anon,params=params).status_code in (401,403)
        assert httpx.post(rest,headers=headers(student),json=row).status_code in (401,403)
        assert httpx.get(rest,headers=headers(student),params={"select":"storage_path"}).status_code in (401,403)
        for h in (anon,headers(student),headers(second),headers(teacher),headers(outside)):
            assert httpx.get(LOCAL+obj,headers=h).status_code in (400,401,403,404)
        assert httpx.get(LOCAL+obj.replace("/authenticated/","/public/")).status_code in (400,401,403,404)

        # Simultaneous submissions keep one row and reject the duplicate.
        race_id = assignment("Race")
        with ThreadPoolExecutor(max_workers=2) as pool:
            results = list(pool.map(lambda _:post(course,race_id,student,"race.pdf",MIME,pdf), range(2)))
        assert sorted(r.status_code for r in results) == [201,409],[(r.status_code,r.text) for r in results]
        assert len(db.get("/rest/v1/assignment_submissions",params={"assignment_id":"eq."+race_id}).raise_for_status().json()) == 1
        # 20 actual browser-to-API writes over an emulated 20 Mbps upload.
        # The exact-size payload checks transport/storage performance, not full PDF parsing.
        bench_ids = [assignment("Performance "+str(i+1)) for i in range(20)]
        perf_page = browser.new_page()
        perf_page.goto(WEB)
        cdp = perf_page.context.new_cdp_session(perf_page)
        cdp.send("Network.enable")
        cdp.send("Network.emulateNetworkConditions", {"offline":False,"latency":10,
                  "downloadThroughput":10_000_000,"uploadThroughput":2_500_000})
        durations = []
        for bench_id in bench_ids:
            result = perf_page.evaluate("""async ({url, token, limit}) => {
              const bytes = new Uint8Array(limit);
              bytes.set(new TextEncoder().encode('%PDF-1.7'));
              const file = new File([bytes], 'benchmark.pdf', {type:'application/pdf'});
              const body = new FormData(); body.append('file',file);
              const start = performance.now();
              const response = await fetch(url,{method:'POST',body,headers:{Authorization:'Bearer '+token}});
              const receipt = await response.json();
              return {status:response.status, elapsed:(performance.now()-start)/1000, size:receipt.size_bytes};
            }""", {"url":route(course,bench_id),"token":student,"limit":LIMIT})
            assert result["status"] == 201 and result["size"] == LIMIT, result
            durations.append(result["elapsed"])
            print(f"PERF {len(durations)}/20: {durations[-1]:.3f}s",flush=True)
        perf_page.close()
        p95 = sorted(durations)[math.ceil(len(durations)*0.95)-1]
        within = sum(t < 5 for t in durations)
        print(f"PERF upload 20 Mbps, 10 MB: {within}/20 under 5s; p95={p95:.3f}s; min={min(durations):.3f}s",flush=True)
        cf = {"course_id":"eq."+course}
        db.patch("/rest/v1/courses",params=cf,json={"status":"draft"}).raise_for_status()
        assert httpx.get(path+"/mine",headers=bearer(student)).status_code == 403
        db.patch("/rest/v1/courses",params=cf,json={"status":"published"}).raise_for_status()
        db.delete("/rest/v1/course_enrollments",params=cf | {"user_id":"eq."+sid}).raise_for_status()
        assert httpx.get(path+"/mine",headers=bearer(student)).status_code == 403
        assert httpx.get(rest,headers=headers(student),params=params).raise_for_status().json() == []
        assert post(course,bad_id,student,"x.pdf",MIME,pdf).status_code == 403
        print("PASS: direct RLS, private objects, concurrent duplicate, draft/revocation",flush=True)
        browser.close()
        assert min(durations) >= 3.7, "Emulated upload speed was not demonstrated"
        assert within >= 19 and p95 < 5, "US72 performance acceptance criterion not met"

if __name__ == "__main__":
    run()
