"""Process-local WSGI fixed-window rate limiter."""

import math
import threading
import time


def rate_headers(limit, remaining, reset_seconds, *, rejected=False):
    """Reset is the number of whole seconds to wait, rounded up."""
    reset = str(max(0, math.ceil(reset_seconds)))
    headers = [
        ("X-RateLimit-Limit", str(limit)),
        ("X-RateLimit-Remaining", str(max(0, remaining))),
        ("X-RateLimit-Reset", reset),
    ]
    if rejected:
        headers.append(("Retry-After", reset))
    return headers


class RateLimit:
    def __init__(
        self,
        app,
        *,
        limit=60,
        window=60,
        enabled=True,
        clock=time.monotonic,
        key=lambda env: env["REMOTE_ADDR"]
    ):
        if type(limit) is not int or limit < 1 or not math.isfinite(window) or window <= 0:
            raise ValueError("limit and window must be positive")
        self.app, self.limit, self.window = app, limit, window
        self.enabled, self.clock, self.key = enabled, clock, key
        self.lock = threading.Lock()
        self.clients = {}
        self.cleanup_at = 0

    def __call__(self, env, start_response):
        if not self.enabled:
            return self.app(env, start_response)
        client = self.key(env)
        with self.lock:
            now = self.clock()
            if now >= self.cleanup_at:
                self.clients = {k: v for k, v in self.clients.items() if v[0] > now}
                self.cleanup_at = now + self.window
            expires, count = self.clients.get(client, (now + self.window, 0))
            if now >= expires:
                expires, count = now + self.window, 0
            if count < self.limit:
                self.clients[client] = (expires, count + 1)
        rejected = count >= self.limit
        headers = rate_headers(self.limit, self.limit - count - 1, expires - now, rejected=rejected)
        if rejected:
            start_response("429 Too Many Requests", headers)
            return [b"Too Many Requests"]

        def respond(status, original, exc_info=None):
            names = {k.lower() for k, _ in headers}
            merged = [(k, v) for k, v in original if k.lower() not in names] + headers
            if exc_info is None:
                return start_response(status, merged)
            return start_response(status, merged, exc_info)

        return self.app(env, respond)
