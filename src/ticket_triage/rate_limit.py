"""In-memory login limiter.

One process, one window. A restart clears the counts. That matches a single
free Render instance. It does not coordinate across more than one process.
"""

import threading
import time

from starlette.requests import Request

from ticket_triage.config import trust_proxy

LOGIN_LIMIT = 10
LOGIN_WINDOW_SECONDS = 60


class LoginLimiter:
    """Sliding window of login attempts keyed by client address."""

    def __init__(self, limit: int, window_seconds: int) -> None:
        self.limit = limit
        self.window_seconds = window_seconds
        self._hits: dict[str, list[float]] = {}
        self._lock = threading.Lock()

    def check(self, key: str, now: float | None = None) -> int | None:
        """Record an attempt.

        Return Retry-After seconds when the key is over the limit.
        Each stored attempt is kept only while it is inside the window.
        An address with none left is removed, so the map does not grow
        for the life of the process.
        """
        moment = time.monotonic() if now is None else now
        with self._lock:
            self._drop_expired(moment)
            recent = self._hits.get(key, [])
            if len(recent) >= self.limit:
                retry = int(self.window_seconds - (moment - recent[0])) + 1
                return max(retry, 1)
            recent.append(moment)
            self._hits[key] = recent
            return None

    def _drop_expired(self, moment: float) -> None:
        empty: list[str] = []
        for key, stamps in self._hits.items():
            recent = [stamp for stamp in stamps if moment - stamp < self.window_seconds]
            if recent:
                self._hits[key] = recent
            else:
                empty.append(key)
        for key in empty:
            del self._hits[key]

    def reset(self) -> None:
        with self._lock:
            self._hits.clear()


login_limiter = LoginLimiter(LOGIN_LIMIT, LOGIN_WINDOW_SECONDS)


def client_address(request: Request) -> str:
    """Address used to bucket login attempts.

    Forwarded headers are used only when ``TRUST_PROXY`` is on, which is the
    Render deployment. There, Cloudflare sets ``CF-Connecting-IP``. If that
    header is absent, the first ``X-Forwarded-For`` hop is the client address
    Render documents. Otherwise the socket peer is used, so a caller who can
    reach the process directly cannot pick a fresh bucket by sending those
    headers.
    """
    if trust_proxy():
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
