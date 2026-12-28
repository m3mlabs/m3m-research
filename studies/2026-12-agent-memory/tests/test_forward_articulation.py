import unittest

from forward_lab.articulation import entries, joined, overlap, packet


class Articulation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows = joined()

    def test_packets_hide_source_and_retain_every_nonempty_result(self):
        masked = packet(list(entries()))
        self.assertEqual(len({r["id"] for r in masked}), len(masked))
        self.assertTrue(all(set(r) == {"id", "case", "text"} for r in masked))
        self.assertEqual({r["id"] for r in masked}, {r["id"] for r in self.rows if r["present"]})

    def test_no_note_is_still_counted(self):
        main = overlap(self.rows, window="main", phase="primary", arm="usual")
        self.assertEqual(main, dict(cases=11, answer=7, saved=0, both=0))
        requested = overlap(self.rows, window="main", phase="primary", arm="asked")
        self.assertEqual(requested, dict(cases=11, answer=5, saved=3, both=2))
        self.assertEqual(overlap(self.rows, window="extension")["cases"], 6)
        with self.assertRaises(ValueError):
            overlap(self.rows[:-1])
        with self.assertRaises(ValueError):
            overlap(self.rows + self.rows)
