from collections.abc import Callable

from fastapi import Depends, HTTPException, status

from app.modules.auth.permissions import Permission, has_any_permission, has_permission
from app.modules.auth.security import get_current_user


def require_permission(
    permission: Permission,
) -> Callable[..., dict[str, object]]:
    def permission_dependency(
        current_user: dict[str, object] = Depends(get_current_user),
    ) -> dict[str, object]:
        if not has_permission(current_user.get("role"), permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden",
            )
        return current_user

    return permission_dependency


def require_any_permission(
    *permissions: Permission,
) -> Callable[..., dict[str, object]]:
    def permission_dependency(
        current_user: dict[str, object] = Depends(get_current_user),
    ) -> dict[str, object]:
        if not has_any_permission(current_user.get("role"), permissions):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Forbidden",
            )
        return current_user

    return permission_dependency
