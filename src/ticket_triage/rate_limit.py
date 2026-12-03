"""In-memory login limiter.

One process, one window. A restart clears the counts. That matches a single
free Render instance. It does not coordinate across more than one process.
"""

import threading
import time
from collections import defaultdict

from starlette.requests import Request

LOGIN_LIMIT = 10
LOGIN_WINDOW_SECONDS = 60


class LoginLimiter:
    """Sliding window of login attempts keyed by client address."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = defaultdict(list)
        self._lock = threading.Lock()

    def check(self, key: str, now: float | None = None) -> int | None:
        """Record an attempt.

        Return Retry-After seconds when the key is over the limit.
        """
        moment = time.monotonic() if now is None else now
        with self._lock:
            recent = [
                stamp
                for stamp in self._hits[key]
                if moment - stamp < self.window_seconds
            ]
            if len(recent) >= self.limit:
                self._hits[key] = recent
                retry = int(self.window_seconds - (moment - recent[0])) + 1
                return max(retry, 1)
            recent.append(moment)
            self._hits[key] = recent
            return None

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


login_limiter = LoginLimiter(LOGIN_LIMIT, LOGIN_WINDOW_SECONDS)


def client_address(request: Request) -> str:
    """Address used to bucket login attempts.

    Render's edge is Cloudflare, which sets ``CF-Connecting-IP`` and does not
    accept a client-supplied copy of that header. When it is present, that is
    the client. Otherwise the first ``X-Forwarded-For`` hop is the client
    address Render documents. The socket peer is the last resort, and on
    Render that peer is the proxy.
    """
    cloudflare = request.headers.get("cf-connecting-ip", "").strip()
    if cloudflare:
        return cloudflare.split(",")[0].strip()
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded.strip():
        first = forwarded.split(",")[0].strip()
        if first:
            return first
    if request.client is None:
        return "unknown"
    return request.client.host
