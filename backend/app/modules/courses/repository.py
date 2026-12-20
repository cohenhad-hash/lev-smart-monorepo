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
        .select("courses!inner(id, course_code, title, lecturer_id)")
        .eq("user_id", str(student_id))
        .eq("role", "student")
        .execute()
    )

    courses = [row["courses"] for row in result.data]
    if not courses:
        return []

    # Team 2 has no foreign key between courses.lecturer_id and users.
    ids = sorted({course["lecturer_id"] for course in courses})
    profiles = (
        client.table("users").select("id, fullName, email").in_("id", ids).execute()
    )
    lecturers = {row["id"]: row for row in profiles.data}
    summaries = []
    for course in courses:
        lecturer = lecturers.get(course["lecturer_id"], {})
        summaries.append({
            "id": course["id"],
            "title": course["title"],
            "course_code": course["course_code"],
            "lecturer_name": lecturer.get("fullName"),
            "lecturer_email": lecturer.get("email"),
        })
    return summaries


def list_teaching_courses(client: Client, lecturer_id: UUID) -> list[dict]:
    return (
        client.table("courses").select("id, course_code, title")
        .eq("lecturer_id", str(lecturer_id)).order("title").execute().data
    )


def find_student(client: Client, identifier: UUID | str) -> UUID | None:
    query = client.table("users").select("id").eq("role", "student")
    if isinstance(identifier, UUID):
        query = query.eq("id", str(identifier))
    else:
        query = query.eq("email", identifier.lower())
    rows = query.limit(1).execute().data
    return UUID(rows[0]["id"]) if rows else None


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


def is_enrolled_student(client: Client, course_id: UUID, user_id: UUID) -> bool:
    result = (
        client.table("course_enrollments").select("id")
        .eq("course_id", str(course_id)).eq("user_id", str(user_id))
        .eq("role", "student").limit(1).execute()
    )
    return bool(result.data)


def insert_topic(client: Client, course_id: UUID, name: str) -> dict:
    result = client.table("course_topics").insert(
        {"course_id": str(course_id), "name": name}
    ).execute()
    return result.data[0]


def list_topics(client: Client, course_id: UUID) -> list[dict]:
    return (
        client.table("course_topics").select("id, course_id, name")
        .eq("course_id", str(course_id)).order("created_at").order("id")
        .execute().data
    )


def get_material_for_edit(client: Client, course_id: UUID, material_id: UUID) -> dict | None:
    result = (
        client.table("course_materials")
        .select("id, course_id, title, description, topic_id, file_path, file_url")
        .eq("id", str(material_id))
        .eq("course_id", str(course_id))
        .limit(1)
        .execute()
    )
    return result.data[0] if result.data else None


def update_material_record(
    client: Client,
    course_id: UUID,
    material_id: UUID,
    changes: dict,
) -> dict | None:
    result = (
        client.table("course_materials")
        .update(changes)
        .eq("id", str(material_id))
        .eq("course_id", str(course_id))
        .select("id, course_id, title, description, topic_id, file_url")
        .execute()
    )
    return result.data[0] if result.data else None


def delete_material_record(client: Client, course_id: UUID, material_id: UUID) -> bool:
    # We fetch first in service to know file_path; here we just delete the row.
    result = (
        client.table("course_materials")
        .delete()
        .eq("id", str(material_id))
        .eq("course_id", str(course_id))
        .execute()
    )
    # If the row did not exist, the service will already have raised 404 on fetch.
    return True
