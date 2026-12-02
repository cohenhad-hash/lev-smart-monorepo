from uuid import UUID

from supabase import Client


COURSE_EDIT_FIELDS = "id, course_code, title, description, semester, syllabus_url"


def insert_student_enrollment(
    client: Client, course_id: UUID, user_id: UUID
) -> None:
    client.table("course_enrollments").insert(
        {
            "course_id": str(course_id),
            "user_id": str(user_id),
            "role": "student",
        },
        returning="minimal",
    ).execute()


def get_course_lecturer_id(client: Client, course_id: UUID) -> UUID | None:
    result = (
        client.table("courses")
        .select("lecturer_id")
        .eq("id", str(course_id))
        .limit(1)
        .execute()
    )

    if not result.data:
        return None

    return UUID(result.data[0]["lecturer_id"])


def list_student_courses(client: Client, student_id: UUID) -> list[dict]:
    result = (
        client.table("course_enrollments")
        .select("courses!inner(id, course_code, title)")
        .eq("user_id", str(student_id))
        .eq("role", "student")
        .execute()
    )

    return [row["courses"] for row in result.data]


def get_course_for_edit(
    client: Client, course_id: UUID, lecturer_id: UUID
) -> dict | None:
    result = (
        client.table("courses")
        .select(COURSE_EDIT_FIELDS)
        .eq("id", str(course_id))
        .eq("lecturer_id", str(lecturer_id))
        .limit(1)
        .execute()
    )

    return result.data[0] if result.data else None


def update_course_details(
    client: Client,
    course_id: UUID,
    lecturer_id: UUID,
    changes: dict[str, str | None],
) -> dict | None:
    result = (
        client.table("courses")
        .update(changes)
        .eq("id", str(course_id))
        .eq("lecturer_id", str(lecturer_id))
        .select(COURSE_EDIT_FIELDS)
        .execute()
    )

    return result.data[0] if result.data else None