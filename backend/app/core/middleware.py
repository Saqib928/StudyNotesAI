"""HTTP middleware for request correlation IDs and latency logging."""

import logging
import time
import uuid

from fastapi import FastAPI, Request

logger = logging.getLogger("studynote.http")


def register_middleware(app: FastAPI) -> None:
    """Attach request ID and structured access timing middleware."""

    @app.middleware("http")
    async def attach_request_context(request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or f"req_{uuid.uuid4().hex[:12]}"
        request.state.request_id = request_id
        started = time.perf_counter()

        response = await call_next(request)

        elapsed_ms = round((time.perf_counter() - started) * 1000.0, 2)
        response.headers["X-Request-ID"] = request_id
        logger.info(
            "%s %s -> %s (%.2fms) [%s]",
            request.method,
            request.url.path,
            response.status_code,
            elapsed_ms,
            request_id,
        )
        return response
