import unittest

from forward_lab.reach import choose, near


class FixedToolProbes(unittest.TestCase):
    def test_hunks(self):
        for span, start, end in [
            ("15,3", 12, 20),
            ("15", 12, 18),
            ("2", 1, 5),
            ("0,0", 1, 3),
            ("25,0", 23, 25),
        ]:
            with self.subTest(span=span):
                patch = f"@@ -{span} +1 @@\n@@ -24 +24 @@\n".encode()
                self.assertEqual(near(patch, 25), (start, end))
        self.assertIsNone(near(b"binary", 25))
        self.assertIsNone(near(b"@@ -0,0 +1 @@\n", 0))

    def test_first_matching_file_is_chosen_before_measuring_recall(self):
        note = dict(spans=[dict(path="a"), dict(path="b")])
        events = [
            dict(prior=[2], commit="other", paths=["b"]),
            dict(prior=[1], commit="unrelated", paths=["c"]),
            dict(prior=[1], commit="first", paths=["b", "a"]),
            dict(prior=[1], commit="second", paths=["b"]),
        ]
        self.assertEqual(choose(note, 1, events), ("first", "a"))
        self.assertEqual(choose(note, 2, events), ("other", "b"))
        self.assertEqual(choose(note, 3, events), (None, None))
