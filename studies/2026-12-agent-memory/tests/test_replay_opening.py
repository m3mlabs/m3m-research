import unittest

from replay_lab.opening import adjust, changed, choose, latest_ancestor


class OpeningTests(unittest.TestCase):
    def test_retreat_past_future_parent_and_boundary(self):
        latest = latest_ancestor(["a 1", "b 5 a", "c 4 a", "d 3 c b"])
        self.assertEqual(latest["d"], 5)
        with self.assertRaises(ValueError):
            latest_ancestor(["m 2 f"])
        graph = (["a", "c", "d"], [1, 4, 3], [1, 4, 5])
        target = dict(base="d", start=2, id="target", base_time=3, created=5, other=1)
        snap = choose(target, graph)
        self.assertEqual(snap["state"], "rewound")
        self.assertEqual(adjust(target, snap), dict(target, base="c", start=1, base_time=4))
        self.assertEqual(choose(dict(target, created=6), graph)["state"], "original")
        self.assertEqual(choose(dict(target, created=1), graph)["state"], "no_ancestor")
        for bad in (dict(snap, state="changed_input"), dict(snap, id="other"), dict(snap, cutoff_max=5)):
            with self.assertRaises(ValueError):
                adjust(target, bad)

    def test_both_changes_and_type_conflicts(self):
        target = dict(paths=["p/x", "file"], test_paths=["tests/stuff"])
        for name in ("p", "p/x", "tests/stuff", "file/subpath"):
            self.assertTrue(changed(target, [name]))
        self.assertFalse(changed(target, ["p/xx", "testing", "p1", "other"]))
