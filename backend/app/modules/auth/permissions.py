from collections.abc import Iterable, Mapping
from enum import Enum
from types import MappingProxyType


class Role(str, Enum):
    USER = "user"
    STUDENT = "student"
    LECTURER = "lecturer"
    ADMIN = "admin"


class Permission(str, Enum):
    PROFILE_READ = "profile:read"
    PROFILE_UPDATE = "profile:update"
    USERS_READ = "users:read"
    USERS_MANAGE = "users:manage"
    ROLES_MANAGE = "roles:manage"

    COURSES_VIEW = "courses:view"
    COURSES_CREATE = "courses:create"
    COURSES_UPDATE = "courses:update"
    COURSES_PUBLISH = "courses:publish"
    COURSES_ENROLL = "courses:enroll"
    COURSES_MANAGE_ENROLLMENTS = "courses:manage_enrollments"
    ASSIGNMENTS_VIEW = "assignments:view"
    ASSIGNMENTS_CREATE = "assignments:create"
    ASSIGNMENTS_UPDATE = "assignments:update"
    ASSIGNMENTS_SUBMIT = "assignments:submit"
    ASSIGNMENTS_GRADE = "assignments:grade"
    COURSE_MATERIALS_VIEW = "course_materials:view"
    COURSE_MATERIALS_UPLOAD = "course_materials:upload"
    COURSE_MATERIALS_UPDATE = "course_materials:update"
    COURSE_MATERIALS_DELETE = "course_materials:delete"
    COURSE_TOPICS_VIEW = "course_topics:view"
    COURSE_TOPICS_MANAGE = "course_topics:manage"

    AI_ASSISTANT_CHAT = "ai_assistant:chat"
    AI_ASSISTANT_EVALUATE = "ai_assistant:evaluate"
    AI_ASSISTANT_SUBMISSIONS_UPLOAD = "ai_assistant:submissions_upload"
    AI_ASSISTANT_SUBMISSIONS_VIEW = "ai_assistant:submissions_view"

    ANALYTICS_VIEW = "analytics:view"
    NOTIFICATIONS_VIEW = "notifications:view"
    NOTIFICATIONS_MANAGE = "notifications:manage"

    ADMIN_OPERATIONS = "admin:operations"


ROLE_PERMISSIONS: Mapping[Role, frozenset[Permission]] = MappingProxyType(
    {
        Role.USER: frozenset(
            {
                Permission.PROFILE_READ,
                Permission.PROFILE_UPDATE,
            }
        ),
        Role.STUDENT: frozenset(
            {
                Permission.PROFILE_READ,
                Permission.PROFILE_UPDATE,
                Permission.COURSES_VIEW,
                Permission.COURSES_ENROLL,
                Permission.ASSIGNMENTS_VIEW,
                Permission.ASSIGNMENTS_SUBMIT,
                Permission.COURSE_MATERIALS_VIEW,
                Permission.AI_ASSISTANT_CHAT,
                Permission.AI_ASSISTANT_SUBMISSIONS_UPLOAD,
                Permission.AI_ASSISTANT_SUBMISSIONS_VIEW,
                Permission.NOTIFICATIONS_VIEW,
            }
        ),
        Role.LECTURER: frozenset(
            {
                Permission.PROFILE_READ,
                Permission.PROFILE_UPDATE,
                Permission.COURSES_VIEW,
                Permission.COURSES_CREATE,
                Permission.COURSES_UPDATE,
                Permission.COURSES_PUBLISH,
                Permission.COURSES_MANAGE_ENROLLMENTS,
                Permission.ASSIGNMENTS_VIEW,
                Permission.ASSIGNMENTS_CREATE,
                Permission.ASSIGNMENTS_UPDATE,
                Permission.ASSIGNMENTS_GRADE,
                Permission.COURSE_MATERIALS_VIEW,
                Permission.COURSE_MATERIALS_UPLOAD,
                Permission.COURSE_MATERIALS_UPDATE,
                Permission.COURSE_MATERIALS_DELETE,
                Permission.COURSE_TOPICS_VIEW,
                Permission.COURSE_TOPICS_MANAGE,
                Permission.AI_ASSISTANT_CHAT,
                Permission.AI_ASSISTANT_EVALUATE,
                Permission.AI_ASSISTANT_SUBMISSIONS_VIEW,
                Permission.ANALYTICS_VIEW,
                Permission.NOTIFICATIONS_VIEW,
            }
        ),
        Role.ADMIN: frozenset(Permission),
    }
)


def _resolve_role(role: str | Role | None) -> Role | None:
    if isinstance(role, Role):
        return role
    if not isinstance(role, str) or not role:
        return None

    try:
        return Role(role)
    except ValueError:
        return None


def get_permissions_for_role(role: str | Role | None) -> frozenset[Permission]:
    """Return a role's immutable permissions, or an empty set for unknown roles."""
    resolved_role = _resolve_role(role)
    if resolved_role is None:
        return frozenset()
    return ROLE_PERMISSIONS[resolved_role]


def has_permission(role: str | Role | None, permission: Permission) -> bool:
    return permission in get_permissions_for_role(role)


def has_any_permission(
    role: str | Role | None,
    permissions: Iterable[Permission],
) -> bool:
    allowed_permissions = get_permissions_for_role(role)
    return any(permission in allowed_permissions for permission in permissions)


def has_all_permissions(
    role: str | Role | None,
    permissions: Iterable[Permission],
) -> bool:
    allowed_permissions = get_permissions_for_role(role)
    if not allowed_permissions:
        return False
    return all(permission in allowed_permissions for permission in permissions)
