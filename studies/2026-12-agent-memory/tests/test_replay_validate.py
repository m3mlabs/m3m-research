import unittest

from replay_lab.validate import normalized, queue, safe_link


class MountTests(unittest.TestCase):
    def test_links_follow_nested_paths_and_check_target(self):
        links = {
            "dir/ok": "../src",
            "other": "dir/ok/a",
            "src/bad": "../../external",
            "file": "dir/ok/bad",
            "absolute": "/tmp/path",
            "loop": "loop",
            "child": "absolute/a",
            "config": "dir/../.git/config",
        }
        for k in ("dir/ok", "other"):
            self.assertTrue(safe_link(k, links))
        for k in ("src/bad", "file", "absolute", "loop", "child", "config"):
            self.assertFalse(safe_link(k, links))
        self.assertEqual(normalized("É"), normalized("e\u0301"))

    def test_screen_order_does_not_use_grade_search_or_later_work(self):
        keys = list("abcdefg")
        rows = [dict(id=k, partial=k == "b") for k in keys]
        cuts = {
            k: dict(audit=dict(partition="screen" if k != "c" else "reserve", embedded=k == "d"))
            for k in keys
        }
        cuts["e"] = {}
        order = queue(rows, cuts)
        self.assertEqual(sorted(order), ["a", "f", "g"])
        self.assertEqual(order, queue(reversed(rows), cuts))
