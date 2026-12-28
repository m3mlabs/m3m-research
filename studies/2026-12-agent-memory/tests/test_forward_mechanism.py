import unittest
from collections import Counter

from forward_lab.analysis import decoded
from forward_lab.archive import OUT
from forward_lab.mechanism import CHAIN, DIRECT, REGULAR, flip


def block(lines):
    return "".join("    " + line + "\n" for line in lines)


class LocalChange(unittest.TestCase):
    def test_flip_is_confined_to_the_chain(self):
        for before, label, after in [
            (CHAIN, "previous", DIRECT),
            (DIRECT, "child", CHAIN),
            (CHAIN[::-1], "advance", CHAIN),
        ]:
            with self.subTest(style=label):
                prefix = block(REGULAR) + "\nif chained:\n"
                suffix = "    cleanup()\n"
                self.assertEqual(
                    flip(prefix + block(before) + suffix), (label, prefix + block(after) + suffix)
                )

    def test_reject_uncertain_targets(self):
        for text in [
            block(REGULAR),
            block(CHAIN) * 2,
            block(CHAIN) + block(DIRECT),
            " " + block(DIRECT),
            block(CHAIN).replace("\n", "\n\n"),
        ]:
            with self.assertRaises(ValueError):
                flip(text)

    def test_probes_are_independent_in_the_archive(self):
        replay = decoded(OUT, "mechanism")
        for row in replay["historical"].values():
            self.assertTrue(row["cleanup"])
            self.assertEqual(row["upstream"] == "47 passed", row["nested"])
        changed = Counter()
        for run in replay["submissions"].values():
            a, b = run["submitted"], run["toggled"]
            self.assertTrue(a["nested"] and a["cleanup"])
            self.assertEqual(b, dict(a, chained=not a["chained"]))
            changed[a["chained"]] += 1
        self.assertEqual(changed, {True: 9, False: 21})
