from fastapi import Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException


class SentinelXError(Exception):
    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class AuthenticationError(SentinelXError):
    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(message=message, code="AUTHENTICATION_ERROR", status_code=401)


class AuthorizationError(SentinelXError):
    def __init__(self, message: str = "You do not have permission to perform this action.") -> None:
        super().__init__(message=message, code="FORBIDDEN", status_code=403)


class NotFoundError(SentinelXError):
    def __init__(self, message: str = "The requested resource was not found.") -> None:
        super().__init__(message=message, code="RESOURCE_NOT_FOUND", status_code=404)


class ConflictError(SentinelXError):
    def __init__(self, message: str = "Resource conflict.") -> None:
        super().__init__(message=message, code="CONFLICT", status_code=409)


class ValidationError(SentinelXError):
    def __init__(self, message: str = "Invalid request data.") -> None:
        super().__init__(message=message, code="VALIDATION_ERROR", status_code=422)


class RateLimitError(SentinelXError):
    def __init__(
        self, message: str = "Too many requests. Please try again later.", retry_after: int = 60
    ) -> None:
        super().__init__(message=message, code="RATE_LIMIT_EXCEEDED", status_code=429)
        self.retry_after = retry_after


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


def error_response(
    request: Request, status_code: int, code: str, message: str, headers: dict | None = None
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "code": code,
                "message": message,
                "request_id": _request_id(request),
            }
        },
        headers=headers,
    )


async def sentinelx_exception_handler(request: Request, exc: SentinelXError) -> JSONResponse:
    headers = None
    if isinstance(exc, RateLimitError):
        headers = {"Retry-After": str(exc.retry_after)}
    return error_response(request, exc.status_code, exc.code, exc.message, headers=headers)


async def http_exception_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
    code = f"HTTP_{exc.status_code}"
    return error_response(request, exc.status_code, code, str(exc.detail))


async def validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = exc.errors()
    first = errors[0] if errors else {}
    loc = ".".join(str(x) for x in first.get("loc", []))
    msg = first.get("msg", "Invalid input")
    detail = f"{loc}: {msg}" if loc else msg
    return error_response(request, 422, "VALIDATION_ERROR", detail)
