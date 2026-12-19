import unittest

from pagination import paginate_and_sort


SAMPLE = [
    {"id": 1, "name": "charlie", "score": 30},
    {"id": 2, "name": "alice", "score": 90},
    {"id": 3, "name": "bob", "score": 60},
]


class TestPagination(unittest.TestCase):
    def test_sort_and_paginate(self):
        first = paginate_and_sort(SAMPLE, limit=2, cursor=0, sort_by="name", allowed_sort_fields=["name", "score"])
        self.assertEqual([r["name"] for r in first["items"]], ["alice", "bob"])
        self.assertTrue(first["meta"]["has_more"])
        self.assertEqual(first["meta"]["next_cursor"], 2)

        second = paginate_and_sort(SAMPLE, limit=2, cursor=2, sort_by="name", allowed_sort_fields=["name", "score"])
        self.assertEqual([r["name"] for r in second["items"]], ["charlie"])
        self.assertFalse(second["meta"]["has_more"])
        self.assertIsNone(second["meta"]["next_cursor"])

    def test_descending_sort_and_limit_cap(self):
        res = paginate_and_sort(SAMPLE, limit=500, max_limit=2, sort_by="score", sort_dir="desc", allowed_sort_fields=["score"])
        self.assertEqual(len(res["items"]), 2)
        self.assertEqual(res["items"][0]["score"], 90)
        self.assertEqual(res["meta"]["limit"], 2)

    def test_empty_results(self):
        res = paginate_and_sort([], limit=10)
        self.assertEqual(res["items"], [])
        self.assertEqual(res["meta"]["total"], 0)
        self.assertFalse(res["meta"]["has_more"])

    def test_invalid_sort_field_rejected(self):
        with self.assertRaises(ValueError):
            paginate_and_sort(SAMPLE, sort_by="secret", allowed_sort_fields=["name"])

    def test_invalid_cursor_or_direction_rejected(self):
        with self.assertRaises(ValueError):
            paginate_and_sort(SAMPLE, cursor=-1)
        with self.assertRaises(ValueError):
            paginate_and_sort(SAMPLE, sort_dir="sideways")


if __name__ == "__main__":
    unittest.main()
