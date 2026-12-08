from __future__ import annotations


class AppError(Exception):
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


def forbidden(message: str = "Forbidden") -> AppError:
    return AppError("FORBIDDEN", message, 403)


def require_admin(user) -> None:
    """403 unless the signed-in user is an admin (shared topics and their images)."""
    if not user.is_admin:
        raise forbidden()


def not_found(message: str = "Not found") -> AppError:
    return AppError("NOT_FOUND", message, 404)


def rate_limited(message: str = "Generation quota exceeded", *, retry_after: int | None = None) -> AppError:
    # Terminal: do not burn worker retries once the daily budget is gone.
    details: dict = {"terminal": True}
    if retry_after is not None:
        details["retry_after"] = retry_after
    return AppError("RATE_LIMITED", message, 429, details)


def generation_unavailable(message: str = "The model is unavailable", *, terminal: bool = False) -> AppError:
    details = {"terminal": True} if terminal else {}
    return AppError("GENERATION_UNAVAILABLE", message, 503, details)
