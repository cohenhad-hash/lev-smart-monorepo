import io
from datetime import datetime, timedelta, timezone
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.modules.courses import service as srv

# IDs for test scenarios
LECTURER_ID = UUID("11111111-1111-1111-1111-111111111111")
STUDENT_ID = UUID("22222222-2222-2222-2222-222222222222")
OTHER_LECTURER_ID = UUID("33333333-3333-3333-3333-333333333333")
COURSE_ID = UUID("aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa")


@pytest.fixture()
def client():
    return TestClient(app)


def auth_headers(token: str = "token"):
    return {"Authorization": f"Bearer {token}"}


def _mock_owner(monkeypatch, lecturer_id=LECTURER_ID):
    # Course owner lookup
    monkeypatch.setattr(srv, "get_course_lecturer_id", lambda client, course_id: lecturer_id)


def _mock_auth(monkeypatch, user_id: UUID):
    # Return dummy supabase client and the requested user id
    monkeypatch.setattr(srv, "get_authenticated_client", lambda token: (object(), user_id))


def _default_assignment_record(payload: dict) -> dict:
    # Builds a DB-like record from insert payload
    now = datetime.now(timezone.utc)
    return {
        "id": str(uuid4()),
        "course_id": payload.get("course_id"),
        "title": payload.get("title"),
        "description": payload.get("description"),
        "due_date": payload.get("due_date"),
        "attachment_path": payload.get("attachment_path"),
        "attachment_url": payload.get("attachment_url"),
        "created_by": payload.get("created_by"),
        "created_at": now.isoformat(),
        "updated_at": now.isoformat(),
    }


# ========== Authorization ==========

def test_post_assignments_unauthenticated_401(client: TestClient):
    data = {
        "title": "HW1",
        "due_date": datetime.now(timezone.utc).isoformat(),
    }
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data)
    assert resp.status_code == 401


def test_post_assignments_non_owner_403(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, STUDENT_ID)
    _mock_owner(monkeypatch, LECTURER_ID)  # student is not owner
    # Avoid any accidental DB call
    monkeypatch.setattr(srv, "insert_assignment", lambda *a, **k: (_ for _ in ()).throw(AssertionError("should not insert")))

    data = {
        "title": "HW1",
        "due_date": datetime.now(timezone.utc).isoformat(),
    }
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data, headers=auth_headers())
    assert resp.status_code == 403


def test_get_assignments_unenrolled_student_403(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, STUDENT_ID)
    _mock_owner(monkeypatch, LECTURER_ID)
    # Not enrolled
    monkeypatch.setattr(srv, "is_enrolled_student", lambda client, course_id, uid: False)
    # Ensure no signed URL is attempted when unauthorized
    monkeypatch.setattr(srv, "_storage_signed_url", lambda *a, **k: (_ for _ in ()).throw(AssertionError("should not be called")))

    resp = client.get(f"/api/courses/{COURSE_ID}/assignments", headers=auth_headers())
    assert resp.status_code == 403


def test_get_assignments_lecturer_can_list_200(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)

    # Return ordered list (as repository is expected to do)
    due1 = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    due2 = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    a1 = _default_assignment_record({"course_id": str(COURSE_ID), "title": "A1", "due_date": due1, "created_by": str(LECTURER_ID)})
    a2 = _default_assignment_record({"course_id": str(COURSE_ID), "title": "A2", "due_date": due2, "created_by": str(LECTURER_ID)})
    monkeypatch.setattr(srv, "list_assignments", lambda client, cid: [a1, a2])

    resp = client.get(f"/api/courses/{COURSE_ID}/assignments", headers=auth_headers())
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list)
    assert [x["title"] for x in body] == ["A1", "A2"]


def test_get_assignments_enrolled_student_can_list_200(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, STUDENT_ID)
    _mock_owner(monkeypatch, LECTURER_ID)
    monkeypatch.setattr(srv, "is_enrolled_student", lambda client, course_id, uid: True)

    monkeypatch.setattr(srv, "list_assignments", lambda client, cid: [])
    resp = client.get(f"/api/courses/{COURSE_ID}/assignments", headers=auth_headers())
    assert resp.status_code == 200
    assert resp.json() == []


# ========== Creation & Validation (POST) ==========

def test_create_assignment_without_attachment_201_and_fields(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)

    def fake_insert(_client, payload: dict):
        rec = _default_assignment_record(payload)
        return rec

    monkeypatch.setattr(srv, "insert_assignment", fake_insert)

    data = {
        "title": "HW1",
        "description": "Do questions 1-3",
        "due_date": (datetime.now(timezone.utc) + timedelta(days=3)).isoformat(),
    }
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data, headers=auth_headers())
    assert resp.status_code == 201
    body = resp.json()
    # Validate AssignmentResponse fields presence and basic types
    for key in ["id", "course_id", "title", "description", "due_date", "attachment_path", "attachment_url", "created_by", "created_at", "updated_at"]:
        assert key in body
    assert body["course_id"] == str(COURSE_ID)
    assert body["title"] == "HW1"
    assert body["attachment_path"] is None
    assert body["attachment_url"] is None
    assert body["created_by"] == str(LECTURER_ID)


def test_create_assignment_with_pdf_upload_stored_and_url(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)

    calls = {}

    def fake_upload(client_obj, bucket: str, path: str, data: bytes, content_type: str | None):
        calls["bucket"] = bucket
        calls["path"] = path
        calls["content_type"] = content_type

    def fake_signed_url(client_obj, bucket: str, path: str, expires_in: int = 3600) -> str:
        return f"https://signed/{path}"

    def fake_insert(_client, payload: dict):
        # Ensure payload contains only the storage path; URL should not be persisted
        assert payload.get("attachment_path")
        assert payload.get("attachment_url") is None
        return _default_assignment_record(payload)

    monkeypatch.setattr(srv, "_storage_upload", fake_upload)
    monkeypatch.setattr(srv, "_storage_signed_url", fake_signed_url)
    monkeypatch.setattr(srv, "insert_assignment", fake_insert)

    files = {
        "file": ("assignment.pdf", b"%PDF-1.4 content", "application/pdf"),
    }
    data = {
        "title": "HW PDF",
        "description": "Please read the PDF",
        "due_date": (datetime.now(timezone.utc) + timedelta(days=5)).isoformat(),
    }
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data, files=files, headers=auth_headers())
    assert resp.status_code == 201
    body = resp.json()
    assert isinstance(body.get("attachment_path"), str)
    assert body["attachment_path"].endswith(".pdf")
    assert body["attachment_url"].startswith("https://signed/")
    # Default bucket name
    assert calls["bucket"] == "course_assignments"
    assert calls["content_type"] == "application/pdf"


def test_create_assignment_blank_title_400(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)
    data = {
        "title": "   ",
        "due_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat(),
    }
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data, headers=auth_headers())
    assert resp.status_code == 400


def test_create_assignment_empty_file_400(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)
    files = {"file": ("empty.pdf", b"", "application/pdf")}
    data = {"title": "Empty File", "due_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data, files=files, headers=auth_headers())
    assert resp.status_code == 400


def test_create_assignment_unsupported_mime_400(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)
    files = {"file": ("archive.zip", b"not empty", "application/zip")}
    data = {"title": "Bad MIME", "due_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data, files=files, headers=auth_headers())
    assert resp.status_code == 400


def test_create_assignment_mismatched_extension_400(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)
    # MIME claims PDF but extension is .docx
    files = {"file": ("doc.docx", b"not empty", "application/pdf")}
    data = {"title": "Mismatch", "due_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data, files=files, headers=auth_headers())
    assert resp.status_code == 400


def test_create_assignment_too_large_413(client: TestClient):
    # Router checks size before calling service; require header to avoid 401.
    big_size = srv.MAX_COURSE_MATERIAL_SIZE_BYTES + 1
    files = {"file": ("big.pdf", b"a" * big_size, "application/pdf")}
    data = {"title": "Big", "due_date": (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()}
    resp = client.post(f"/api/courses/{COURSE_ID}/assignments", data=data, files=files, headers=auth_headers())
    assert resp.status_code == 413


# ========== Listing (GET) ==========

def test_get_assignments_ordering_by_due_then_created_at(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)

    now = datetime.now(timezone.utc)
    # Prepare already-ordered data: a1 due earlier than a2; a3 same due as a2 but earlier created_at
    a1 = {
        "id": str(uuid4()),
        "course_id": str(COURSE_ID),
        "title": "A1",
        "description": None,
        "due_date": (now + timedelta(days=1)).isoformat(),
        "attachment_path": None,
        "attachment_url": None,
        "created_by": str(LECTURER_ID),
        "created_at": (now + timedelta(hours=1)).isoformat(),
        "updated_at": (now + timedelta(hours=1)).isoformat(),
    }
    a3 = {
        "id": str(uuid4()),
        "course_id": str(COURSE_ID),
        "title": "A3",
        "description": None,
        "due_date": (now + timedelta(days=2)).isoformat(),
        "attachment_path": None,
        "attachment_url": None,
        "created_by": str(LECTURER_ID),
        "created_at": (now + timedelta(hours=2)).isoformat(),
        "updated_at": (now + timedelta(hours=2)).isoformat(),
    }
    a2 = {
        "id": str(uuid4()),
        "course_id": str(COURSE_ID),
        "title": "A2",
        "description": None,
        "due_date": (now + timedelta(days=2)).isoformat(),
        "attachment_path": None,
        "attachment_url": None,
        "created_by": str(LECTURER_ID),
        "created_at": (now + timedelta(hours=3)).isoformat(),
        "updated_at": (now + timedelta(hours=3)).isoformat(),
    }
    # Repository is expected to enforce ordering; return in desired order
    monkeypatch.setattr(srv, "list_assignments", lambda client, cid: [a1, a3, a2])

    resp = client.get(f"/api/courses/{COURSE_ID}/assignments", headers=auth_headers())
    assert resp.status_code == 200
    body = resp.json()
    assert [x["title"] for x in body] == ["A1", "A3", "A2"]


def test_get_assignments_empty_list_when_none(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)
    monkeypatch.setattr(srv, "list_assignments", lambda client, cid: [])
    resp = client.get(f"/api/courses/{COURSE_ID}/assignments", headers=auth_headers())
    assert resp.status_code == 200
    assert resp.json() == []


def test_get_assignments_generates_signed_urls_for_authorized(client: TestClient, monkeypatch: pytest.MonkeyPatch):
    _mock_auth(monkeypatch, LECTURER_ID)
    _mock_owner(monkeypatch, LECTURER_ID)

    # One assignment with attachment path
    rec = _default_assignment_record({
        "course_id": str(COURSE_ID),
        "title": "A with file",
        "due_date": (datetime.now(timezone.utc)).isoformat(),
        "attachment_path": "some/path/file.pdf",
        "attachment_url": None,
        "created_by": str(LECTURER_ID),
    })
    monkeypatch.setattr(srv, "list_assignments", lambda client, cid: [rec])
    monkeypatch.setattr(srv, "_storage_signed_url", lambda client, bucket, path, expires_in=3600: f"https://signed/{path}")

    resp = client.get(f"/api/courses/{COURSE_ID}/assignments", headers=auth_headers())
    assert resp.status_code == 200
    body = resp.json()
    assert isinstance(body, list) and len(body) == 1
    assert body[0]["attachment_path"] == "some/path/file.pdf"
    assert body[0]["attachment_url"].startswith("https://signed/")
