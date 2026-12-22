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


def load_student_dashboard_data(student_id: str) -> Dict[str, Any]:
    data = load_dashboard_data()
    student = next(
        (
            user
            for user in data["users"]
            if user["id"] == student_id and user["role"] == "student"
        ),
        None,
    )
    if student is None:
        student = next(user for user in data["users"] if user["role"] == "student")

    student = {**student, "id": student_id}
    student_submissions = [
        submission
        for submission in data["submissions"]
        if submission["student_id"] == student_id
    ]
    submitted_assignment_ids = {
        submission["assignment_id"]
        for submission in student_submissions
        if submission["status"] == "submitted"
    }
    assignments = data["assignments"]
    courses_by_id = {course["course_id"]: course for course in data["courses"]}
    grades = [
        submission["grade"]
        for submission in student_submissions
        if submission["grade"] is not None
    ]
    submitted_count = sum(
        assignment["assignment_id"] in submitted_assignment_ids
        for assignment in assignments
    )

    return {
        "student": student,
        "averageGrade": sum(grades) / len(grades) if grades else None,
        "assignmentsProgress": {
            "submitted": submitted_count,
            "total": len(assignments),
            "percentage": round(submitted_count / len(assignments) * 100)
            if assignments
            else 0,
        },
        "upcomingAssignments": [
            {
                "id": assignment["assignment_id"],
                "title": assignment["title"],
                "courseName": courses_by_id.get(assignment["course_id"], {}).get(
                    "title", ""
                ),
                "dueDate": assignment["due_date"],
                "status": "לא התחיל",
            }
            for assignment in assignments
            if assignment["assignment_id"] not in submitted_assignment_ids
        ],
    }
