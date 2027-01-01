from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.modules.courses import repository, schemas, service


def test_enrollment_checks_owner_before_student_lookup():
    db = MagicMock()
    db.table.return_value.select.return_value.eq.return_value.limit.return_value.execute.return_value.data = [
        {"lecturer_id": str(uuid4())}
    ]
    with pytest.raises(service.EnrollmentPermissionError):
        service.enroll_student(db, uuid4(), "a@example.org", uuid4())
    db.table.assert_called_once_with("courses")


def test_enrollment_by_email(monkeypatch):
    owner, course, student = uuid4(), uuid4(), uuid4()
    db = MagicMock()
    monkeypatch.setattr(service, "get_course_lecturer_id", lambda *_: owner)
    lookup = db.table.return_value.select.return_value.eq.return_value
    lookup.eq.return_value.limit.return_value.execute.return_value.data = [{"id": str(student)}]
    service.enroll_student(db, course, "A@example.org", owner)
    lookup.eq.assert_called_once_with("email", "a@example.org")
    db.table.return_value.insert.assert_called_once_with(
        {"course_id": str(course), "user_id": str(student), "role": "student"},
        returning="minimal",
    )


def test_mine_filters_student_role_and_enriches_lecturer():
    db = MagicMock()
    student, teacher = uuid4(), str(uuid4())
    query = db.table.return_value.select.return_value
    course = {"id": str(uuid4()), "title": "SQL", "course_code": "DB", "lecturer_id": teacher}
    query.eq.return_value.eq.return_value.execute.return_value.data = [{"courses": course}]
    query.in_.return_value.execute.return_value.data = [
        {"id": teacher, "fullName": "Lecturer", "email": "a@example.org"}
    ]
    result = repository.list_student_courses(db, student)
    query.eq.assert_called_once_with("user_id", str(student))
    query.eq.return_value.eq.assert_called_once_with("role", "student")
    query.in_.assert_called_once_with("id", [teacher])
    summary = schemas.StudentCourse(**result[0])
    assert summary.lecturer_name == "Lecturer" and summary.lecturer_email == "a@example.org"


def test_empty_enrollments_skip_profiles():
    db = MagicMock()
    db.table.return_value.select.return_value.eq.return_value.eq.return_value.execute.return_value.data = []
    assert repository.list_student_courses(db, uuid4()) == []
    db.table.assert_called_once_with("course_enrollments")


def test_reject_invalid_email():
    with pytest.raises(ValidationError):
        schemas.EnrollmentByEmail(email="bad")


def test_reject_non_http_syllabus():
    with pytest.raises(ValidationError):
        schemas.CourseCreateRequest(
            title="SQL", course_code="DB", semester="A", description="Intro",
            lecturer_id="mock", syllabus_url="ftp://example.org/file",
        )
