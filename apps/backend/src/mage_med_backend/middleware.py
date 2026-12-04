"""Request correlation middleware."""

import logging
import re
from datetime import UTC, datetime
from time import perf_counter
from uuid import uuid4

from starlette.middleware.base import BaseHTTPMiddleware, RequestResponseEndpoint
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

logger = logging.getLogger(__name__)
_REQUEST_ID_PATTERN = re.compile(r"^[A-Za-z0-9._:-]{1,128}$")


class RequestIdMiddleware(BaseHTTPMiddleware):
    """Attach a validated request ID and emit payload-free access logs."""

    async def dispatch(self, request: Request, call_next: RequestResponseEndpoint) -> Response:
        supplied_id = request.headers.get("X-Request-ID", "")
        request_id = supplied_id if _REQUEST_ID_PATTERN.fullmatch(supplied_id) else str(uuid4())
        request.state.request_id = request_id
        request.state.execution_request_id = str(uuid4())
        if request.url.path.startswith("/api/v1"):
            limit = request.app.state.api_max_body_bytes
            if request.url.path == "/api/v1/auth/login":
                limit = min(limit, 4096)
            parts = []
            size = 0
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    return JSONResponse(
                        status_code=413,
                        headers={"X-Request-ID": request_id},
                        content={
                            "error": {
                                "code": "upload_too_large",
                                "message": "Request exceeds configured body limit",
                                "request_id": request_id,
                            }
                        },
                    )
                parts.append(chunk)
            request._body = b"".join(parts)
        started_at = datetime.now(UTC)
        started = perf_counter()
        response = await call_next(request)
        response.headers["X-Request-ID"] = request_id
        response.headers["X-Execution-Request-ID"] = request.state.execution_request_id
        operations = getattr(request.app.state, "operations_service", None)
        if operations is not None:
            operations.record_request(
                request, response, started_at, (perf_counter() - started) * 1000
            )
        logger.info(
            "request completed",
            extra={
                "request_id": request.state.execution_request_id,
                "method": request.method,
                "path": getattr(request.scope.get("route"), "path", "unmatched"),
                "status_code": response.status_code,
                "duration_ms": round((perf_counter() - started) * 1000, 2),
            },
        )
        return response
