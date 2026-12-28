"""Check boundaries, joint receipts, missing prefixes and continuation order without inference."""

import unittest
from datetime import timedelta

from local_window import END, OPEN, ORIGINAL, PATHS, digest, matched, utc, verify


def stamp(i, when, copy="first"):
    return dict(
        id=str(i),
        sha256=f"{i:064x}",
        copy=copy,
        requested_utc=when.isoformat(),
        receipt_utc=when.isoformat(),
    )


def seal(streams):
    out = {}
    for k in PATHS:
        ids = [v["sha256"] for v in streams.get(k, []) if v["copy"] != "again"]
        out[k] = dict(n=len(ids), digest=digest(ids))
    return dict(at=OPEN.isoformat(), streams=out)


class Window(unittest.TestCase):
    def test_cutoffs(self):
        for stream, stop in ORIGINAL.items():
            with self.subTest(stream=stream):
                self.assertTrue(matched(stream, 1, stop - timedelta(microseconds=1), True, None))
                self.assertTrue(matched(stream, 2, stop, False, None))
                with self.assertRaises(AssertionError):
                    matched(stream, 1, stop, True, None)
                with self.assertRaises(AssertionError):
                    matched(stream, 1, OPEN - timedelta(seconds=1), False, seal({}))
                with self.assertRaises(AssertionError):
                    matched(stream, 1, END, True, seal({}))
                self.assertFalse(matched(stream, 1, OPEN, True, seal({})))

    def test_partial_history(self):
        x = stamp(1, utc(4, 29))
        early = dict(queue_writer=[x, dict(x, copy="again")])
        bottle = seal(early)
        self.assertEqual(verify(early, None)["queue_writer"], (2, 0))
        early["queue_writer"].append(stamp(2, OPEN))
        self.assertEqual(verify(early, bottle)["queue_writer"], (2, 1))
        with self.assertRaises(AssertionError):
            verify({}, bottle)
        early["queue_writer"][1] = stamp(4, utc(4, 29), "again")
        with self.assertRaises(AssertionError):
            verify(early, bottle)

    def test_changed_order(self):
        q = [stamp(i, utc(4, 12)) for i in range(10)]
        bottles = seal(dict(queue_writer=q))
        with self.assertRaises(AssertionError):
            verify(dict(queue_writer=q[::-1]), bottles)
        q[-1] = stamp(13, utc(4, 12))
        with self.assertRaises(AssertionError):
            verify(dict(queue_writer=q), bottles)

    def test_review_when_allocation_only_partly_complete(self):
        z = dict(queue_reader=[stamp(1, utc(4, 29))], late_writer=[stamp(1, utc(4, 30), "1")])
        self.assertEqual(verify(z, None)["late_writer"], (1, 0))
        z["late_writer"] = [stamp(1, utc(4, 29), "1")]
        with self.assertRaises(AssertionError):
            verify(z, None)
        z["late_writer"] = [stamp(1, OPEN, "1")]
        with self.assertRaises(AssertionError):
            verify(z, seal({"queue_reader": z["queue_reader"]}))

    def test_order_after_seal(self):
        z = dict(
            queue_reader=[stamp(i, utc(7, 45)) for i in range(4480)],
            late_writer=[stamp(1, utc(8, 0), "1")],
        )
        self.assertEqual(verify(z, seal({}))["late_writer"], (0, 1))
        z["late_writer"] = [stamp(1, utc(7, 0), "1")]
        with self.assertRaises(AssertionError):
            verify(z, seal({}))


if __name__ == "__main__":
    unittest.main()
