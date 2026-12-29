from typing import get_args

import pytest

from app.modules.auth.permissions import (
    ROLE_PERMISSIONS,
    Permission,
    Role,
    get_permissions_for_role,
    has_all_permissions,
    has_any_permission,
    has_permission,
)
from app.modules.user_roles.schemas import UserRole


def test_role_permissions_cover_every_canonical_role():
    assert set(ROLE_PERMISSIONS) == set(Role)
    assert {role.value for role in Role} == set(get_args(UserRole))


def test_user_has_only_minimal_profile_permissions():
    assert get_permissions_for_role(Role.USER) == frozenset(
        {
            Permission.PROFILE_READ,
            Permission.PROFILE_UPDATE,
        }
    )
    assert not has_permission(Role.USER, Permission.COURSES_VIEW)
    assert not has_permission(Role.USER, Permission.ROLES_MANAGE)


def test_student_can_use_learning_features_but_not_manage_them():
    assert has_permission("student", Permission.COURSES_VIEW)
    assert has_permission("student", Permission.ASSIGNMENTS_SUBMIT)
    assert has_permission("student", Permission.COURSE_MATERIALS_VIEW)
    assert not has_permission("student", Permission.COURSES_CREATE)
    assert not has_permission("student", Permission.COURSES_MANAGE_ENROLLMENTS)
    assert not has_permission("student", Permission.ASSIGNMENTS_CREATE)
    assert not has_permission("student", Permission.ROLES_MANAGE)


def test_lecturer_can_manage_courses_without_admin_permissions():
    assert has_permission(Role.LECTURER, Permission.COURSES_CREATE)
    assert has_permission(Role.LECTURER, Permission.COURSES_PUBLISH)
    assert has_permission(Role.LECTURER, Permission.ASSIGNMENTS_CREATE)
    assert has_permission(Role.LECTURER, Permission.ASSIGNMENTS_GRADE)
    assert has_permission(Role.LECTURER, Permission.ANALYTICS_VIEW)
    assert not has_permission(Role.LECTURER, Permission.ROLES_MANAGE)
    assert not has_permission(Role.LECTURER, Permission.USERS_MANAGE)
    assert not has_permission(Role.LECTURER, Permission.ADMIN_OPERATIONS)


def test_admin_has_all_management_permissions():
    assert get_permissions_for_role("admin") == frozenset(Permission)
    assert has_permission(Role.ADMIN, Permission.ROLES_MANAGE)
    assert has_permission(Role.ADMIN, Permission.ADMIN_OPERATIONS)


@pytest.mark.parametrize("role", [None, "", "owner", "STUDENT", " Student ", "student "])
def test_unknown_or_noncanonical_role_fails_closed(role):
    assert get_permissions_for_role(role) == frozenset()
    assert not has_permission(role, Permission.PROFILE_READ)
    assert not has_any_permission(role, [Permission.PROFILE_READ])
    assert not has_all_permissions(role, [Permission.PROFILE_READ])


def test_permission_helpers_accept_iterables_and_preserve_all_semantics():
    assert has_any_permission(
        Role.STUDENT,
        (permission for permission in [Permission.COURSES_VIEW, Permission.ROLES_MANAGE]),
    )
    assert has_all_permissions(
        Role.LECTURER,
        iter([Permission.COURSES_CREATE, Permission.ASSIGNMENTS_CREATE]),
    )
    assert not has_all_permissions(
        Role.STUDENT,
        [Permission.COURSES_VIEW, Permission.COURSES_CREATE],
    )
    assert not has_any_permission(Role.STUDENT, [])
    assert has_all_permissions(Role.STUDENT, [])


def test_role_permission_mapping_and_values_are_immutable():
    with pytest.raises(TypeError):
        ROLE_PERMISSIONS[Role.STUDENT] = frozenset()
    with pytest.raises(AttributeError):
        get_permissions_for_role(Role.STUDENT).add(Permission.ROLES_MANAGE)
