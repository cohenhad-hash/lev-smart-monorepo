import logging
from collections.abc import Callable

from fastapi import Depends, Request

from app.modules.auth.http_errors import raise_forbidden
from app.modules.auth.permissions import Permission, has_any_permission, has_permission
from app.modules.auth.security import get_current_user

_security_logger = logging.getLogger("lev_smart.security.rbac")


def _log_access_denied(
    request: Request,
    current_user: dict[str, object],
    required_permissions: tuple[Permission, ...],
) -> None:
    _security_logger.warning(
        "RBAC_ACCESS_DENIED user_id=%s email=%s role=%s "
        "required_permissions=%s method=%s path=%s",
        current_user.get("id") or current_user.get("user_id"),
        current_user.get("email"),
        current_user.get("role"),
        ",".join(permission.value for permission in required_permissions),
        request.method,
        request.url.path,
    )


def require_permission(permission: Permission) -> Callable[..., dict[str, object]]:
    def permission_dependency(
        request: Request,
        current_user: dict[str, object] = Depends(get_current_user),
    ) -> dict[str, object]:
        if not has_permission(current_user.get("role"), permission):
            _log_access_denied(request, current_user, (permission,))
            raise_forbidden(
                required_permission=permission.value,
            )
        return current_user

    return permission_dependency


def require_any_permission(
    *permissions: Permission,
) -> Callable[..., dict[str, object]]:
    def permission_dependency(
        request: Request,
        current_user: dict[str, object] = Depends(get_current_user),
    ) -> dict[str, object]:
        if not has_any_permission(current_user.get("role"), permissions):
            _log_access_denied(request, current_user, permissions)
            raise_forbidden(
                required_permission=[permission.value for permission in permissions],
            )
        return current_user

    return permission_dependency
