import unittest

from pagination import if_none_match, page_etag, paginate_and_sort


class ResponseTests(unittest.TestCase):
    def test_etags(self):
        page = {"items": [{"a": 1, "b": 2}]}
        weak = page_etag(page)
        strong = page_etag({"items": [{"b": 2, "a": 1}]}, weak=False)
        self.assertEqual(weak, "W/" + strong)
        self.assertTrue(if_none_match(weak, strong))
        self.assertTrue(if_none_match('"a,b", ' + strong, weak))
        self.assertTrue(if_none_match("*", weak))
        for header in (None, '"other"', strong.strip('"'), page_etag({"items": []})):
            self.assertFalse(if_none_match(header, weak))

    def test_projection_after_sort_and_filter(self):
        rows = [{"id": 1, "rank": 2}, {"id": 2, "rank": 1}]
        options = dict(limit=1, sort_by="rank", allowed_sort_fields=["rank"],
                       filters=[("id", "gte", 1)], allowed_filter_fields=["id"])
        full = paginate_and_sort(rows, **options)
        result = paginate_and_sort(rows, fields=["id"], **options)
        self.assertEqual(result["items"], [{"id": 2}])
        self.assertEqual(result["meta"], full["meta"])
        self.assertNotEqual(page_etag(result), page_etag(full))
        self.assertEqual(rows[1]["rank"], 1)

    def test_empty_and_unknown(self):
        self.assertEqual(paginate_and_sort([], fields=["id"])["items"], [])
        with self.assertRaises(ValueError):
            paginate_and_sort([{"id": 1}], fields=["missing"])
        with self.assertRaises(ValueError):
            paginate_and_sort([], fields=["missing"], allowed_fields=["id"])
