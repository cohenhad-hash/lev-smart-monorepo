from copy import deepcopy
from typing import Any, Dict


COURSES = [
    {
        "course_id": "uuid-string",
        "course_code": "CS101",
        "title": "מבוא להנדסת תוכנה",
        "description": "תיאור הקורס והדרישות",
        "semester": "תשפ\"ז א'",
        "lecturer_id": "uuid-of-lecturer",
        "ta_ids": ["uuid-of-ta-1", "uuid-of-ta-2"],
        "syllabus_url": "https://supabase-storage-url/syllabus.pdf",
        "created_at": "2026-11-25T10:00:00Z",
    }
]

ASSIGNMENTS = [
    {
        "assignment_id": "uuid-string",
        "course_id": "uuid-string",
        "title": "תרגיל בית 1 - תכנון מסד נתונים",
        "instructions": "יש להגיש קובץ ERD בפורמט PDF או PNG...",
        "rubric_or_solution_url": "https://supabase-storage-url/rubric.pdf",
        "due_date": "2026-12-05T23:59:00Z",
        "max_score": 100,
        "allowed_file_types": [".pdf", ".png", ".zip"],
        "created_at": "2026-11-25T11:00:00Z",
    }
]

SUBMISSIONS = [
    {
        "submission_id": "uuid-string",
        "assignment_id": "uuid-string",
        "course_id": "uuid-string",
        "student_id": "uuid-of-student",
        "file_url": "https://supabase-storage-url/student_erd.pdf",
        "student_notes": "הערות הסטודנט בעת ההגשה",
        "submitted_at": "2026-12-04T18:20:00Z",
        "status": "submitted",
        "grade": None,
        "ai_feedback_id": None,
    }
]

COURSE_MATERIALS = [
    {
        "material_id": "uuid-string",
        "course_id": "uuid-string",
        "title": "הרצאה 1 - ארכיטקטורת מערכות",
        "type": "presentation",
        "file_url": "https://supabase-storage-url/lecture1.pdf",
        "uploaded_by": "uuid-of-lecturer",
        "uploaded_at": "2026-11-25T10:30:00Z",
    }
]

USERS = [
    {
        "id": "00000000-0000-0000-0000-000000000001",
        "email": "user.demo@moodle-app.local",
        "fullName": "נועה כהן",
        "role": "user",
        "isLocked": False,
        "twoFactorEnabled": False,
        "createdAt": "2026-11-25T08:00:00Z",
    },
    {
        "id": "00000000-0000-0000-0000-000000000002",
        "email": "student.demo@moodle-app.local",
        "fullName": "דניאל לוי",
        "role": "student",
        "isLocked": False,
        "twoFactorEnabled": True,
        "createdAt": "2026-11-25T08:05:00Z",
        "enrolledCourseIds": [
            "10000000-0000-0000-0000-000000000001",
            "10000000-0000-0000-0000-000000000002",
        ],
    },
    {
        "id": "00000000-0000-0000-0000-000000000003",
        "email": "lecturer.demo@moodle-app.local",
        "fullName": "ד\"ר רון אברהמי",
        "role": "lecturer",
        "isLocked": False,
        "twoFactorEnabled": True,
        "createdAt": "2026-11-25T08:10:00Z",
        "taughtCourseIds": [
            "10000000-0000-0000-0000-000000000001",
            "10000000-0000-0000-0000-000000000002",
        ],
    },
    {
        "id": "00000000-0000-0000-0000-000000000004",
        "email": "admin.demo@moodle-app.local",
        "fullName": "מיכל שפירא",
        "role": "admin",
        "isLocked": False,
        "twoFactorEnabled": True,
        "createdAt": "2026-11-25T08:15:00Z",
    },
]


def load_dashboard_data() -> Dict[str, Any]:
    data = {
        "courses": COURSES,
        "assignments": ASSIGNMENTS,
        "submissions": SUBMISSIONS,
        "course_materials": COURSE_MATERIALS,
        "users": USERS,
    }
    return deepcopy(data)
