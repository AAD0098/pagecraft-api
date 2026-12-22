import unittest
from concurrent.futures import ThreadPoolExecutor

from rate_limit import TokenBucket


def app(env, start_response):
    start_response("200 OK", [("Content-Type", "text/plain")])
    return [b"ok"]


def request(bucket, client="a"):
    response = []
    bucket({"REMOTE_ADDR": client}, lambda status, headers: response.extend([status, dict(headers)]))
    return tuple(response)


class TokenBucketTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.bucket = TokenBucket(app, capacity=2, refill_rate=0.5, clock=lambda: self.now)

    def test_burst_and_fractional_refill(self):
        status, headers = request(self.bucket)
        self.assertEqual(status, "200 OK")
        self.assertEqual(headers["X-RateLimit-Remaining"], "1")
        self.assertEqual(headers["Content-Type"], "text/plain")
        self.assertEqual(request(self.bucket)[1]["X-RateLimit-Remaining"], "0")
        status, headers = request(self.bucket)
        self.assertEqual(status, "429 Too Many Requests")
        self.assertEqual(headers["Retry-After"], "2")
        self.now = 1.25
        self.assertEqual(request(self.bucket)[1]["Retry-After"], "1")
        self.now = 2
        self.assertEqual(request(self.bucket)[0], "200 OK")
        self.assertEqual(request(self.bucket)[1]["Retry-After"], "2")

    def test_independent_clients_and_idle_cleanup(self):
        request(self.bucket, "a")
        request(self.bucket, "a")
        self.assertEqual(request(self.bucket, "b")[0], "200 OK")
        self.now = 100
        self.assertEqual(request(self.bucket)[1]["X-RateLimit-Remaining"], "1")
        self.assertNotIn("b", self.bucket.clients)
        self.assertEqual(request(self.bucket)[0], "200 OK")
        self.assertIn("Retry-After", request(self.bucket)[1])

    def test_fast_refill_keeps_fraction_after_success(self):
        bucket = TokenBucket(app, capacity=2, refill_rate=2, clock=lambda: self.now)
        request(bucket)
        request(bucket)
        self.now = 0.75
        self.assertEqual(request(bucket)[0], "200 OK")
        self.now = 1
        self.assertEqual(request(bucket)[0], "200 OK")
        self.assertEqual(request(bucket)[1]["Retry-After"], "1")

    def test_concurrent_requests_share_one_quota(self):
        with ThreadPoolExecutor(max_workers=4) as pool:
            results = list(pool.map(request, [self.bucket] * 20))
        self.assertEqual(sum(status == "200 OK" for status, _ in results), 2)

    def test_bypass_and_custom_key(self):
        bucket = TokenBucket(app, capacity=1, refill_rate=1, key=lambda env: "shared",
                             clock=lambda: self.now)
        request(bucket, "a")
        self.assertIn("Retry-After", request(bucket, "b")[1])
        bucket.enabled = False
        self.assertEqual(request(bucket), ("200 OK", {"Content-Type": "text/plain"}))

    def test_invalid_configuration(self):
        for capacity in (0, -1, True, 1.5):
            with self.assertRaises(ValueError):
                TokenBucket(app, capacity=capacity, refill_rate=1)
        for rate in (0, -1, False, None, float("inf"), float("nan")):
            with self.assertRaises(ValueError):
                TokenBucket(app, capacity=1, refill_rate=rate)
