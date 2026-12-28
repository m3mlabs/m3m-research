import unittest

from replay_lab.links import chains, origins, ranges, source_path, touched


class LineTests(unittest.TestCase):
    def test_hunk_and_mapping(self):
        old = touched(
            b"--- a/src.py\n+++ b/src.py\n@@ -37,3 +37,2 @@\n-foo()\n-# comment\n-something\n+new\n+lines\n@@ -58 +57,0 @@\n-delete\n"
        )
        self.assertEqual(old, {37: (37, 39), 39: (37, 39), 58: (57, 57)})
        self.assertEqual(ranges({37, 38, 39, 58}), ["-L", "37,39", "-L", "58,58"])
        a = "a" * 40
        out = f"{a} 7 58 1\n{a} 14 37 3\n".encode()
        result = list(origins(out, old, {a: "TASK"}))
        self.assertEqual([r["was"] for r in result], [7, 14, 16])
        with self.assertRaisesRegex(ValueError, "Duplicate"):
            list(origins(out + out, old, {}))
        with self.assertRaisesRegex(ValueError, "Missing"):
            list(origins(b"", old, {}))

    def test_three_steps_require_a_shared_replacement(self):
        b = dict(previous="A", added=[4, 7], was=20, old=2, path="main.py")
        c = dict(previous="B", was=6, old=56, path="main.py")

        def match(middle):
            return chains("C", {"B": {"witnesses": [middle]}, "C": {"witnesses": [c, c]}})

        self.assertEqual(len(match(b)), 1)
        self.assertFalse(match(dict(b, path="else.py")))
        self.assertFalse(match(dict(b, added=[2, 6])))
        self.assertFalse(match(dict(b, added=[6, 6])))

    def test_implementation_path_screen(self):
        for f in ("src/click/core.py", "cli/main.go", "cli/main.ts", "lib/file.kt"):
            self.assertTrue(source_path(f))
        for f in (
            "README.md",
            "doc/whats-new.rst",
            "CHANGELOG.md",
            "tests/a.py",
            "src/a_test.go",
            "main.spec.ts",
        ):
            self.assertFalse(source_path(f))
