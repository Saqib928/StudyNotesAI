"""Structured domain exceptions and unified JSON error handlers."""

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

logger = logging.getLogger("studynote.errors")


class ErrorCode:
    """Machine-readable error codes returned inside error.code."""

    VALIDATION_ERROR = "VALIDATION_ERROR"
    UNAUTHORIZED = "UNAUTHORIZED"
    CONFLICT = "CONFLICT"
    NOT_FOUND = "NOT_FOUND"
    YOUTUBE_TRANSCRIPT_UNAVAILABLE = "YOUTUBE_TRANSCRIPT_UNAVAILABLE"
    PDF_NO_EXTRACTABLE_TEXT = "PDF_NO_EXTRACTABLE_TEXT"
    PDF_TOO_LARGE = "PDF_TOO_LARGE"
    DAILY_QUOTA_EXCEEDED = "DAILY_QUOTA_EXCEEDED"
    RPM_RATE_LIMITED = "RPM_RATE_LIMITED"
    AI_SERVICE_UNAVAILABLE = "AI_SERVICE_UNAVAILABLE"
    LLM_OUTPUT_MALFORMED = "LLM_OUTPUT_MALFORMED"
    INTERNAL_SERVER_ERROR = "INTERNAL_SERVER_ERROR"


class AppException(Exception):
    """Base application exception rendered into a uniform error response."""

    def __init__(
        self,
        *,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details or {}


class UnauthorizedError(AppException):
    def __init__(self, message: str = "Authentication required.") -> None:
        super().__init__(status_code=status.HTTP_401_UNAUTHORIZED, code=ErrorCode.UNAUTHORIZED, message=message)


class ConflictError(AppException):
    def __init__(self, message: str) -> None:
        super().__init__(status_code=status.HTTP_409_CONFLICT, code=ErrorCode.CONFLICT, message=message)


class NotFoundError(AppException):
    def __init__(self, message: str = "Resource not found.") -> None:
        super().__init__(status_code=status.HTTP_404_NOT_FOUND, code=ErrorCode.NOT_FOUND, message=message)


class SourceExtractionError(AppException):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None) -> None:
        super().__init__(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, code=code, message=message, details=details)


class PayloadTooLargeError(AppException):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(status_code=status.HTTP_413_CONTENT_TOO_LARGE, code=code, message=message)


class DailyQuotaExceededError(AppException):
    def __init__(self, *, limit: int, reset_at_utc: str) -> None:
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code=ErrorCode.DAILY_QUOTA_EXCEEDED,
            message=f"Daily AI request limit reached ({limit}/{limit}). Resets at {reset_at_utc}.",
            details={"remaining": 0, "limit": limit, "reset_at_utc": reset_at_utc},
        )


class RpmRateLimitError(AppException):
    def __init__(self, retry_after_seconds: int = 30) -> None:
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            code=ErrorCode.RPM_RATE_LIMITED,
            message="Too many AI requests in a short window. Please wait a moment.",
            details={"retry_after_seconds": retry_after_seconds},
        )


class AIServiceUnavailableError(AppException):
    def __init__(self, message: str = "AI service is temporarily unavailable. Please retry.") -> None:
        super().__init__(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, code=ErrorCode.AI_SERVICE_UNAVAILABLE, message=message)


class LLMOutputMalformedError(AppException):
    def __init__(self, message: str = "AI returned an invalid output format. Please retry.") -> None:
        super().__init__(status_code=status.HTTP_502_BAD_GATEWAY, code=ErrorCode.LLM_OUTPUT_MALFORMED, message=message)


def _error_json(status_code: int, code: str, message: str, details: dict[str, Any], request_id: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "success": False,
            "error": {"code": code, "message": message, "details": details, "request_id": request_id},
        },
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Attach global FastAPI exception handlers for consistent error envelopes."""

    @app.exception_handler(AppException)
    async def on_app_error(request: Request, exc: AppException) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        logger.warning("app_error code=%s status=%s req_id=%s", exc.code, exc.status_code, req_id)
        return _error_json(exc.status_code, exc.code, exc.message, exc.details, req_id)

    @app.exception_handler(RequestValidationError)
    async def on_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        fields = [{"field": ".".join(str(p) for p in e.get("loc", [])), "msg": e.get("msg", "")} for e in exc.errors()]
        return _error_json(status.HTTP_422_UNPROCESSABLE_CONTENT, ErrorCode.VALIDATION_ERROR, "Invalid request data.", {"fields": fields}, req_id)

    @app.exception_handler(Exception)
    async def on_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        req_id = getattr(request.state, "request_id", "unknown")
        logger.exception("unhandled_error req_id=%s", req_id, exc_info=exc)
        return _error_json(status.HTTP_500_INTERNAL_SERVER_ERROR, ErrorCode.INTERNAL_SERVER_ERROR, "Internal server error.", {}, req_id)

