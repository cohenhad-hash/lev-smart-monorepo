import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from app.modules.courses.repository import persist_course_draft
from app.modules.courses.schemas import Course

COURSE_DATA_PATH = (
    Path(__file__).parents[1]
    / "app"
    / "modules"
    / "courses"
    / "Course.json"
)


class InsertQuery:
    def __init__(self):
        self.payload = None

    def table(self, _table_name):
        return self

    def insert(self, payload):
        self.payload = payload
        return self

    def select(self, _fields):
        return self

    def execute(self):
        return SimpleNamespace(data=[self.payload])


class CourseDraftRepositoryTests(unittest.TestCase):
    def test_insert_payload_uses_course_id_without_legacy_id(self):
        with COURSE_DATA_PATH.open(encoding="utf-8") as course_file:
            course = Course.model_validate(json.load(course_file))
        query = InsertQuery()

        with patch(
            "app.modules.courses.repository._get_supabase_client",
            return_value=query,
        ):
            saved_course = persist_course_draft(course)

        self.assertNotIn("id", query.payload)
        self.assertEqual(query.payload["course_id"], str(course.course_id))
        self.assertEqual(saved_course.course_id, course.course_id)


if __name__ == "__main__":
    unittest.main()
