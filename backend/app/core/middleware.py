"""
HTTP middleware: request IDs, access logging and a simple in-process rate limiter.

The rate limiter is a fixed one-minute window per client IP. It is deliberately simple:
ARGUS runs as a single process, so no shared store (Redis) is required. If the backend is
ever scaled to several processes, move this to a reverse proxy or a shared store.
"""

import logging
import threading
import time
import uuid
from collections import defaultdict

from fastapi import Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import BaseHTTPMiddleware

logger = logging.getLogger("argus.http")

# Paths that should never be rate limited (health probes, docs).
_EXEMPT_PREFIXES = ("/health", "/api/v1/health", "/docs", "/redoc", "/api/v1/openapi.json")


class RequestContextMiddleware(BaseHTTPMiddleware):
    def __init__(self, app, requests_per_minute: int = 240):
        super().__init__(app)
        self.limit = requests_per_minute
        self._lock = threading.Lock()
        self._windows: dict[str, tuple[int, int]] = defaultdict(lambda: (0, 0))

    def _allow(self, client: str) -> bool:
        if self.limit <= 0:
            return True
        window = int(time.time() // 60)
        with self._lock:
            win, count = self._windows[client]
            if win != window:
                win, count = window, 0
            count += 1
            self._windows[client] = (win, count)
            if len(self._windows) > 10_000:  # bound memory
                self._windows = defaultdict(lambda: (0, 0), {k: v for k, v in self._windows.items() if v[0] == window})
            return count <= self.limit

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID", "")[:64] or uuid.uuid4().hex[:12]
        request.state.request_id = request_id
        client = request.client.host if request.client else "unknown"

        if request.method != "OPTIONS" and not request.url.path.startswith(_EXEMPT_PREFIXES):
            if not self._allow(client):
                return JSONResponse(
                    status_code=429,
                    content={"detail": "Too many requests. Please wait a minute and try again.",
                             "code": "rate_limited", "request_id": request_id},
                    headers={"Retry-After": "60", "X-Request-ID": request_id},
                )

        start = time.perf_counter()
        response = await call_next(request)
        elapsed_ms = (time.perf_counter() - start) * 1000
        response.headers["X-Request-ID"] = request_id
        if not request.url.path.startswith(_EXEMPT_PREFIXES):
            logger.info("%s %s -> %s %.0fms [%s]", request.method, request.url.path,
                        response.status_code, elapsed_ms, request_id)
        return response
