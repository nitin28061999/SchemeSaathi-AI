import logging
import time
from uuid import uuid4

from app.core.request_context import request_id_var


logger = logging.getLogger("scheme_saathi.http")


class RequestContextMiddleware:
    """Attach a server-generated request ID to each HTTP request."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = str(uuid4())
        token = request_id_var.set(request_id)

        started_at = time.perf_counter()
        status_code = 500

        async def send_with_request_id(message):
            nonlocal status_code

            if message["type"] == "http.response.start":
                status_code = message["status"]

                headers = list(message.get("headers", []))
                headers.append(
                    (b"x-request-id", request_id.encode("ascii"))
                )

                message = {
                    **message,
                    "headers": headers,
                }

            await send(message)

        try:
            await self.app(scope, receive, send_with_request_id)

        except Exception:
            logger.error(
                "Unhandled HTTP request exception",
                extra={
                    "request_id": request_id,
                    "method": scope.get("method"),
                    "status_code": 500,
                    "event": "http_request_failed",
                    "outcome": "error",
                },
            )
            raise

        finally:
            duration_ms = round(
                (time.perf_counter() - started_at) * 1000,
                2,
            )

            route = scope.get("route")
            route_path = getattr(route, "path", None)

            logger.info(
                "HTTP request completed",
                extra={
                    "request_id": request_id,
                    "method": scope.get("method"),
                    "path": route_path,
                    "status_code": status_code,
                    "duration_ms": duration_ms,
                    "event": "http_request_completed",
                    "outcome": (
                        "success" if status_code < 500 else "error"
                    ),
                },
            )

            request_id_var.reset(token)
