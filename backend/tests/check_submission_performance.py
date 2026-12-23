"""Bounded, isolated US72 throughput check. Not a production load test."""
import math
import os
from datetime import datetime, timedelta, timezone
from uuid import uuid4

import httpx
from playwright.sync_api import sync_playwright
from check_topics_stack import user, API, WEB, LOCAL

LIMIT = 10_000_000

def run():
    assert LOCAL == "http://127.0.0.1:54321" and os.getenv("GITHUB_ACTIONS") == "true"
    owner, _ = user()
    sid, student = user()
    course = str(uuid4())
    key = os.environ["SERVICE_ROLE_KEY"]
    with httpx.Client(base_url=LOCAL, headers={"apikey": key, "Authorization": f"Bearer {key}"}, timeout=30) as db:
        db.post("/rest/v1/courses", json=dict(course_id=course,course_code=course[:6],title="US72 performance",
            lecturer_id=owner,status="published",description="",semester="A",syllabus_url="",
            created_at="2026-01-01T00:00:00Z")).raise_for_status()
        db.post("/rest/v1/course_enrollments",json=dict(course_id=course,user_id=sid,role="student")).raise_for_status()
        ids = [str(uuid4()) for _ in range(20)]
        due = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        db.post("/rest/v1/assignments",json=[dict(id=aid,course_id=course,title=f"Performance {i+1}",
            description="",due_date=due,created_by=owner) for i,aid in enumerate(ids)]).raise_for_status()
    durations = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(timeout=30000)
        try:
            page = browser.new_page()
            page.goto(WEB, timeout=30000)
            cdp = page.context.new_cdp_session(page)
            cdp.send("Network.enable")
            cdp.send("Network.emulateNetworkConditions", {"offline":False,"latency":10,
                     "downloadThroughput":10_000_000,"uploadThroughput":2_500_000})
            for i, aid in enumerate(ids,1):
                print(f"PERF starting {i}/20",flush=True)
                result = page.evaluate("""async ({url,token,limit}) => {
                  const bytes = new Uint8Array(limit);
                  bytes.set(new TextEncoder().encode('%PDF-1.7'));
                  const body = new FormData();
                  body.append('file', new File([bytes], 'benchmark.pdf',{type:'application/pdf'}));
                  const controller = new AbortController();
                  const timer = setTimeout(() => controller.abort(), 20000);
                  const start = performance.now();
                  try {
                    const response = await fetch(url,{method:'POST',body,signal:controller.signal,
                                                     headers:{Authorization:'Bearer '+token}});
                    const receipt = await response.json();
                    return {status:response.status,elapsed:(performance.now()-start)/1000,size:receipt.size_bytes};
                  } finally { clearTimeout(timer); }
                }""",{"url":f"{API}/api/courses/{course}/assignments/{aid}/submissions","token":student,"limit":LIMIT})
                assert result["status"] == 201 and result["size"] == LIMIT, result
                durations.append(result["elapsed"])
                print(f"PERF {i}/20: {durations[-1]:.3f}s",flush=True)
        finally:
            browser.close()
    p95 = sorted(durations)[math.ceil(len(durations)*0.95)-1]
    within = sum(t < 5 for t in durations)
    print(f"PERF upload 20 Mbps, 10 MB: {within}/20 under 5s; p95={p95:.3f}s; min={min(durations):.3f}s",flush=True)
    assert min(durations) >= 3.7, "Emulated upload speed was not demonstrated"
    assert within >= 19 and p95 < 5, "US72 performance acceptance criterion not met"

if __name__ == "__main__":
    run()
