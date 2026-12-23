import io
from uuid import uuid4, UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.modules.courses.router import router, require_access_token
import app.modules.courses.router as routes_mod
from app.modules.courses import service as svc
from app.modules.courses.service import EnrollmentPermissionError, MaterialUnavailableError


@pytest.fixture()
def app_client_authed():
    app = FastAPI()
    app.include_router(router)
    # Override authentication to simulate an authenticated user
    app.dependency_overrides[require_access_token] = lambda: "test-token"
    client = TestClient(app)
    return client


@pytest.fixture()
def app_client_noauth():
    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    return client


def auth_headers():
    return {"Authorization": "Bearer test-token"}


def test_update_material_success_multipart_calls_service(app_client_authed, monkeypatch):
    course_id = uuid4()
    material_id = uuid4()

    captured = {}

    def fake_update_material(token, c_id, m_id, changes, new_file):
        captured["token"] = token
        captured["course_id"] = c_id
        captured["material_id"] = m_id
        captured["changes"] = changes
        captured["new_file"] = new_file
        return {
            "id": str(material_id),
            "course_id": str(course_id),
            "title": changes.get("title") or "Old",
            "description": changes.get("description"),
            "topic_id": changes.get("topic_id"),
            "file_url": "https://storage.example/material.pdf",
        }

    monkeypatch.setattr(routes_mod, "update_material", fake_update_material)

    files = {"file": ("new.txt", io.BytesIO(b"hello"), "text/plain")}
    data = {"title": "חדש", "description": "desc", "topic_id": str(uuid4())}
    resp = app_client_authed.put(
        f"/api/courses/{course_id}/materials/{material_id}", data=data, files=files, headers=auth_headers()
    )
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert body["id"] == str(material_id)
    assert captured["token"] == "test-token"
    assert UUID(captured["course_id"].hex) == course_id if isinstance(captured["course_id"], UUID) else True
    assert isinstance(captured["new_file"], tuple) and captured["new_file"][0] and captured["new_file"][2] == "new.txt"


def test_delete_material_success(app_client_authed, monkeypatch):
    course_id = uuid4()
    material_id = uuid4()

    called = {"yes": False}

    def fake_delete_material(token, c_id, m_id):
        called["yes"] = True
        return None

    monkeypatch.setattr(routes_mod, "delete_material", fake_delete_material)

    resp = app_client_authed.delete(
        f"/api/courses/{course_id}/materials/{material_id}", headers=auth_headers()
    )
    assert resp.status_code == 204, resp.text
    assert called["yes"] is True


def test_update_unauthenticated_401(app_client_noauth):
    course_id = uuid4()
    material_id = uuid4()
    resp = app_client_noauth.put(f"/api/courses/{course_id}/materials/{material_id}", data={})
    assert resp.status_code == 401


def test_delete_unauthenticated_401(app_client_noauth):
    course_id = uuid4()
    material_id = uuid4()
    resp = app_client_noauth.delete(f"/api/courses/{course_id}/materials/{material_id}")
    assert resp.status_code == 401


def test_update_forbidden_403(app_client_authed, monkeypatch):
    course_id = uuid4()
    material_id = uuid4()

    def fake_update_material(*args, **kwargs):
        raise EnrollmentPermissionError("אין לך הרשאה לפעולה זו בקורס.")

    monkeypatch.setattr(routes_mod, "update_material", fake_update_material)
    resp = app_client_authed.put(f"/api/courses/{course_id}/materials/{material_id}", data={}, headers=auth_headers())
    assert resp.status_code == 403


def test_update_not_found_404(app_client_authed, monkeypatch):
    course_id = uuid4()
    material_id = uuid4()

    def fake_update_material(*args, **kwargs):
        raise MaterialUnavailableError("החומר אינו קיים או לא זמין.")

    monkeypatch.setattr(routes_mod, "update_material", fake_update_material)
    resp = app_client_authed.put(f"/api/courses/{course_id}/materials/{material_id}", data={}, headers=auth_headers())
    assert resp.status_code == 404


def test_service_delete_removes_storage(monkeypatch):
    # Unit test the service layer cleanup behavior
    course_id = uuid4()
    material_id = uuid4()
    owner_id = uuid4()

    class DummyClient:
        def __init__(self):
            class Storage:
                def __init__(self, outer):
                    self.outer = outer

                def from_(self, bucket):
                    class Bucket:
                        def __init__(self, outer, bucket):
                            self.outer = outer
                            self.bucket = bucket

                        def remove(self, paths):
                            outer = self.outer
                            outer._removed = list(paths)
                            return None

                        def upload(self, *args, **kwargs):
                            return None

                        def get_public_url(self, path):
                            return {"publicURL": f"https://example.com/{path}"}

                    return Bucket(self.outer, bucket)

            self.storage = Storage(self)

    dummy = DummyClient()
    monkeypatch.setattr(svc, "get_authenticated_client", lambda token: (dummy, owner_id))
    monkeypatch.setattr(svc, "get_course_lecturer_id", lambda client, c: owner_id)
    monkeypatch.setattr(svc, "get_material_for_edit", lambda client, c, m: {
        "id": str(material_id), "course_id": str(course_id), "file_path": f"{course_id}/{material_id}/old.pdf"
    })
    monkeypatch.setattr(svc, "delete_material_record", lambda client, c, m: True)

    # Call
    svc.delete_material("token", course_id, material_id)

    # Verify removal called
    assert getattr(dummy, "_removed", []) == [f"{course_id}/{material_id}/old.pdf"]


def test_service_update_replaces_storage_and_cleans_old(monkeypatch):
    course_id = uuid4()
    material_id = uuid4()
    owner_id = uuid4()

    class DummyClient:
        def __init__(self):
            class Storage:
                def __init__(self, outer):
                    self.outer = outer

                def from_(self, bucket):
                    class Bucket:
                        def __init__(self, outer, bucket):
                            self.outer = outer
                            self.bucket = bucket

                        def remove(self, paths):
                            outer = self.outer
                            outer._removed = list(paths)
                            return None

                        def upload(self, path, data, opts):
                            outer = self.outer
                            outer._uploaded = (path, bytes(data), opts)
                            return None

                        def get_public_url(self, path):
                            return {"publicURL": f"https://example.com/{path}"}

                    return Bucket(self.outer, bucket)

            self.storage = Storage(self)

    dummy = DummyClient()
    monkeypatch.setattr(svc, "get_authenticated_client", lambda token: (dummy, owner_id))
    monkeypatch.setattr(svc, "get_course_lecturer_id", lambda client, c: owner_id)
    monkeypatch.setattr(svc, "get_material_for_edit", lambda client, c, m: {
        "id": str(material_id), "course_id": str(course_id), "file_path": f"{course_id}/{material_id}/old.pdf"
    })
    monkeypatch.setattr(svc, "update_material_record", lambda client, c, m, ch: {
        "id": str(material_id), "course_id": str(course_id), "title": ch.get("title", "t"),
        "description": ch.get("description"), "topic_id": ch.get("topic_id"), "file_url": ch.get("file_url")
    })

    new_bytes = b"new-content"
    result = svc.update_material("token", course_id, material_id, {"title": "X"}, (new_bytes, "text/plain", "new.txt"))
    assert result["file_url"].endswith("new.txt")
    assert getattr(dummy, "_uploaded")[0].endswith("/new.txt")
    assert getattr(dummy, "_removed", []) == [f"{course_id}/{material_id}/old.pdf"]
