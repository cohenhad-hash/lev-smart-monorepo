from uuid import UUID

from .repository import is_enrolled_student, read_materials, published_course, material_folders


class NotEnrolled(Exception):
    pass


class MaterialMissing(Exception):
    pass


def student_materials(
    client, user_id: UUID, course_id: UUID, material_id: UUID | None = None, *, file_only=False, folders=False
):
    if not is_enrolled_student(client, course_id, user_id):
        raise NotEnrolled
    if not published_course(client, course_id):
        raise NotEnrolled
    if folders:
        return material_folders(client, course_id)
    if file_only and material_id is None:
        raise MaterialMissing
    rows = read_materials(client, course_id, material_id, file_only=file_only)
    if material_id is None:
        return rows
    if not rows:
        raise MaterialMissing
    return rows[0]
