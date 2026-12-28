import unittest

from memory_lab.mine import pairs
from memory_lab.overlap import changed_lines


class PastOnly(unittest.TestCase):
    def test_context_is_distinct_from_modified_lines(self):
        direct, near = changed_lines(b"@@ -5,2 +5 @@ fn\n@@ -15 +14 @@ fn\n")
        self.assertEqual(direct, {5, 6, 15})
        self.assertEqual(near, {2, 3, 4, 7, 8, 9, 12, 13, 14, 16, 17, 18})
        self.assertEqual(changed_lines(b"@@ -5,0 +6,7 @@ fn\n"), (set(), {3, 4, 5, 6, 7, 8}))
        self.assertEqual(changed_lines(b"@@ -0,0 +1 @@ fn\n"), (set(), {1, 2, 3}))

    def test_windows_and_negatives(self):
        history = [
            dict(sha=str(i), issue=k, paths=[f])
            for i, (k, f) in enumerate(
                [("1", "a"), ("1", "a"), ("1", "b"), ("2", "a"), (None, "a"), (None, "b")]
            )
        ]
        examples = list(pairs(history, 2))
        self.assertEqual(len(examples), 4)
        self.assertEqual([len(e["later_candidates"]) for e in examples], [1, 1, 0, 1])
        labels = [x["issue_relation"] for e in examples for x in e["later_candidates"]]
        self.assertEqual(labels, ["same", "different", "unknown"])
        self.assertEqual(examples[1]["later_candidates"][0]["lag"], 2)
        self.assertRaises(ValueError, list, pairs(history, 6))
