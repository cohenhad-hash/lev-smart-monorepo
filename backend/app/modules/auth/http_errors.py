from typing import NoReturn

from fastapi import HTTPException, status


def build_forbidden_detail(
    code: str,
    message: str,
    **extra: object,
) -> dict[str, object]:
    return {"code": code, "message": message, **extra}


def raise_forbidden(
    code: str = "FORBIDDEN",
    message: str = "You do not have permission to perform this action.",
    **extra: object,
) -> NoReturn:
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=build_forbidden_detail(code, message, **extra),
    )
