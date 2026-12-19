import unittest
from unittest.mock import Mock

from pagination import paginate_and_sort
from rate_limit import RateLimit


class PagingTests(unittest.TestCase):
    def test_pages(self):
        rows = [{"group": 1, "rank": r, "id": i} for i, r in [(3, 1), (2, 2), (1, 2)]]
        opts = dict(
            limit=1,
            sort_keys=[("group", "asc"), ("rank", "desc")],
            tie_breaker="id",
            allowed_sort_fields=["group", "rank", "id"],
            cursor_secret=b"test-only",
        )
        page = paginate_and_sort(rows, **opts)
        self.assertEqual(page["items"][0]["id"], 1)
        token = page["meta"]["next_cursor"]
        second = paginate_and_sort(rows[::-1], cursor=token, **opts)
        self.assertEqual(second["items"][0]["id"], 2)
        for invalid in (token + "x", "!", 1, token[:-1] + "!"):
            with self.assertRaises(ValueError):
                paginate_and_sort(rows, cursor=invalid, **opts)
        for change in (
            {"tie_breaker": "bad"},
            {"sort_keys": [("rank", "asc")]},
            {"cursor_secret": b"wrong"},
        ):
            with self.assertRaises(ValueError):
                paginate_and_sort(rows, cursor=token, **{**opts, **change})

    def test_limits(self):
        now = 0
        start = Mock()
        limiter = RateLimit(lambda env, start: [b"ok"], limit=1, window=3, clock=lambda: now)
        env = {"REMOTE_ADDR": "a"}
        self.assertEqual(limiter(env, start), [b"ok"])
        limiter(env, start)
        self.assertEqual(start.call_args.args[0], "429 Too Many Requests")
        self.assertEqual(dict(start.call_args.args[1])["Retry-After"], "3")
        self.assertEqual(limiter({"REMOTE_ADDR": "b"}, start), [b"ok"])
        now = 3
        self.assertEqual(limiter(env, start), [b"ok"])
        limiter.enabled = False
        self.assertEqual(limiter(env, start), [b"ok"])

    def test_headers(self):
        def app(env, start):
            start("200 OK", [])
            return []

        limiter = RateLimit(app, limit=2, window=5, clock=lambda: 0)
        for remaining, denied in [(1, False), (0, False), (0, True)]:
            start = Mock()
            limiter({"REMOTE_ADDR": "a"}, start)
            headers = dict(start.call_args.args[1])
            self.assertEqual(headers["X-RateLimit-Limit"], "2")
            self.assertEqual(headers["X-RateLimit-Remaining"], str(remaining))
            self.assertEqual(headers["X-RateLimit-Reset"], "5")
            self.assertEqual("Retry-After" in headers, denied)

    def test_filter_pages(self):
        rows = [dict(id=i, name=n, group=1) for i, n in enumerate(["beta", "ABC", "abc", "ABC"])]
        opts = dict(
            limit=1,
            cursor_secret=b"test",
            sort_keys=[("group", "asc"), ("id", "desc")],
            allowed_sort_fields=["group", "id"],
            allowed_filter_fields=["name", "group", "id"],
            filters=[
                ("name", "contains", "Ab"),
                ("group", "eq", 1),
                ("id", "gte", 1),
                ("id", "lte", 2),
                ("id", "in", [1, 2, 3]),
            ],
        )
        page = paginate_and_sort(rows, **opts)
        self.assertEqual(page["items"][0]["id"], 2)
        token = page["meta"]["next_cursor"]
        self.assertEqual(paginate_and_sort(rows, cursor=token, **opts)["items"][0]["id"], 1)
        for field, op in [("secret", "eq"), ("id", "bad"), ("id", "eq")]:
            with self.assertRaises(ValueError):
                paginate_and_sort(rows, **{**opts, "cursor": token, "filters": [(field, op, 1)]})
