import unittest

from memory_lab.incident import HANDBOOK, LINE, delivered, linked


class Incident(unittest.TestCase):
    def test_clipping_a_document_is_not_linking_the_evidence(self):
        self.assertFalse(linked(["api/limits.py:1-10", HANDBOOK + ":2-2"]))
        self.assertFalse(linked([HANDBOOK + f":1-{LINE - 1}"]))
        self.assertTrue(linked([HANDBOOK + f":{LINE}-7"]))
        self.assertTrue(linked([HANDBOOK + f":{LINE}"]))
        self.assertTrue(linked([HANDBOOK]))

    def test_record_delivery_and_drift_independent(self):
        future = dict(
            entries=[
                dict(spans=["x.py"], reason="old reason"),
                dict(spans=["x.py", HANDBOOK], reason="second reason"),
            ],
            start="",
            hook="m3m: 2 mems\n  old reason",
        )
        r = delivered(future, "old reason")
        self.assertFalse(r["new_delivered"])
        self.assertTrue(r["new_linked"])
        self.assertFalse(r["warning"])
        future.update(start="m3m: open drift: 1", hook="  second reason")
        r = delivered(future, "old reason")
        self.assertTrue(r["warning"])
        self.assertTrue(r["new_delivered"])
        self.assertFalse(r["entries"][0]["delivered"])
        self.assertTrue(r["entries"][1]["delivered"])
