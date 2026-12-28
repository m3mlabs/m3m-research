import unittest

from log_lab.constraints import labels, support
from log_lab.frame import read


class Constraints(unittest.TestCase):
    def test_signed_locations_and_eligible_links(self):
        rows = labels()
        for entry, r, grade, sources in zip(
            read("constraints")["rows"], read("frame")["rows"], rows, read("sources")["rows"], strict=True
        ):
            self.assertEqual(support(r, grade, sources), entry["urls"])
            self.assertEqual(grade["level"], entry["level"])
            self.assertEqual(grade["where"].split(), [x["selection"] for x in entry["locations"]])
            for loc in entry["locations"]:
                self.assertIn("/blob/" + r["commit"] + "/", loc["url"])
                self.assertEqual(len(loc["sha256"]), 64)
        self.assertEqual([r["case"] for r in rows if r["level"] == "thread"], [1, 9, 36])

    def test_fail_closed_on_ineligible_evidence(self):
        with self.assertRaises(ValueError):
            support({"case": 1}, labels()[0], dict(case=1, documents=[dict(status="late", url="late")]))
