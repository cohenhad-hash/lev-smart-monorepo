from unittest import TestCase
from unittest.mock import MagicMock, patch
from uuid import uuid4

from pydantic import ValidationError

from app.modules.courses import schemas, service


class TopicTests(TestCase):
    def setUp(self):
        self.course, self.owner, self.student = uuid4(), uuid4(), uuid4()
        self.db = MagicMock()
        self.auth = patch.object(service, "get_authenticated_client").start()
        self.addCleanup(patch.stopall)
        self.auth.return_value = self.db, self.owner
        self.lookup = self.db.table.return_value.select.return_value.eq.return_value
        self.lookup.limit.return_value.execute.return_value.data = [{"lecturer_id": str(self.owner)}]
        self.request = schemas.TopicCreate(name="  שבוע 1 ")

    def test_invalid_names(self):
        for name in ["", "   ", None, 3, "a" * 121, "a\x00b"]:
            with self.assertRaises(ValidationError):
                schemas.TopicCreate(name=name)
        with self.assertRaises(ValidationError):
            schemas.TopicCreate(name="x", course_id=self.course)

    def test_owner_creates(self):
        insert = self.db.table.return_value.insert
        row = dict(id=str(uuid4()), course_id=str(self.course), name="שבוע 1")
        insert.return_value.execute.return_value.data = [row]
        self.assertEqual(service.create_topic("token", self.course, self.request), row)
        insert.assert_called_once_with({"name": "שבוע 1", "course_id": str(self.course)})

    def test_non_owner_cannot_create(self):
        self.auth.return_value = self.db, self.student
        with self.assertRaises(service.EnrollmentPermissionError):
            service.create_topic("token", self.course, self.request)
        self.db.table.return_value.insert.assert_not_called()

    def test_missing_course(self):
        self.lookup.limit.return_value.execute.return_value.data = []
        with self.assertRaises(service.CourseUnavailableError):
            service.get_topics("token", self.course)

    def test_enrollment_and_filter(self):
        self.auth.return_value = self.db, self.student
        membership = self.lookup.eq.return_value.eq.return_value.limit.return_value.execute.return_value
        membership.data = []
        with self.assertRaises(service.EnrollmentPermissionError):
            service.get_topics("token", self.course)
        membership.data = [{"id": str(uuid4())}]
        self.lookup.order.return_value.order.return_value.execute.return_value.data = []
        self.assertEqual(service.get_topics("token", self.course), [])
        self.lookup.eq.assert_called_with("user_id", str(self.student))
        self.lookup.eq.return_value.eq.assert_called_with("role", "student")
        self.db.table.return_value.select.return_value.eq.assert_called_with("course_id", str(self.course))


def test_topics_http(monkeypatch):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app.modules.courses.router import router

    app = FastAPI()
    app.include_router(router)
    client = TestClient(app)
    course, other, owner, student = uuid4(), uuid4(), uuid4(), uuid4()
    rows = []

    def insert(db, cid, name):
        row = dict(id=str(uuid4()), course_id=str(cid), name=name)
        rows.append(row)
        return row

    monkeypatch.setattr(service, "get_authenticated_client", lambda token: (None, owner if token == "owner" else student))
    monkeypatch.setattr(service, "get_course_lecturer_id", lambda db, cid: owner)
    monkeypatch.setattr(service, "is_enrolled_student", lambda db, cid, uid: cid == course and uid == student)
    monkeypatch.setattr(service, "insert_topic", insert)
    monkeypatch.setattr(service, "list_topics", lambda db, cid: [r for r in rows if r["course_id"] == str(cid)])
    path = f"/api/courses/{course}/topics"
    second = f"/api/courses/{other}/topics"
    teacher = {"Authorization": "Bearer owner"}
    learner = {"Authorization": "Bearer student"}
    assert client.get(path).status_code == 401
    assert client.get(path, headers=learner).json() == []
    assert client.post(path, headers=teacher, json={"name": " "}).status_code == 422
    assert client.post(path, headers=learner, json={"name": "x"}).status_code == 403
    result = client.post(path, headers=teacher, json={"name": " Week 1 "})
    assert result.status_code == 201 and result.json()["name"] == "Week 1"
    assert client.get(path, headers=learner).json() == [result.json()]
    assert client.get(second, headers=learner).status_code == 403
    assert client.get(second, headers=teacher).json() == []
