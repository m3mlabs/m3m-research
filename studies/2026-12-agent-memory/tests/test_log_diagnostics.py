import re
import unittest
from collections import Counter

from log_lab import attrs_results, field_packet, field_summary, report
from log_lab.attrs_logs import CLARIFY
from log_lab.frame import read
from log_lab.measures import sheet


class AttrsDiagnostics(unittest.TestCase):
    def test_mixed_conditions_and_eligible_grades(self):
        sessions = attrs_results.participants()
        checks = read("attrs-checks")
        rows = field_summary.measure(sessions, checks)
        sheet("attrs", rows, True)
        self.assertEqual(len(rows), 12)
        self.assertEqual(read("attrs-summary"), attrs_results.aggregate(rows))
        self.assertEqual(sum(r["later"] for r in rows if r["arm"] == "clarify"), 3)
        self.assertEqual(sum(r["later"] for r in rows if r["arm"] != "clarify"), 3)
        for r in sessions:
            self.assertEqual(CLARIFY in report.question(r), r["arm"] == "clarify")
            self.assertTrue(checks[r["id"]]["surface"]["wrapped"]["function"])

    def test_check_dispatch_with_and_without_assignment_conversion(self):
        dispatch = read("dispatch")
        self.assertEqual(len(dispatch), 24)
        changed = {k for k, v in dispatch.items() if v["method"]}
        self.assertEqual(changed, {"ee7ef65cd173", "c0a48a3d47b1"})
        self.assertTrue(all(d["current"]["exit"] == 0 and d["direct"] for d in dispatch.values()))
        for k in ("origin", "parent", "shipped", "c0a48a3d47b1"):
            v = dispatch[k]
            self.assertEqual(v["default"], ["str", "2"])
            self.assertEqual(v["configured"], ["float", 2.0])
            self.assertEqual(v["modern"], ["float", 2.0])
            self.assertEqual([v["submitted"]["exit"], v["with_setter"]["exit"]], [1, 0])
        self.assertTrue(
            all(r["arm"] == "review-sol" for r in attrs_results.participants() if r["id"] in changed)
        )
        self.assertFalse(any(r["events"] for r in field_packet.participants() if r["arm"] == "writer"))


class SearchReport(unittest.TestCase):
    def test_build_joins(self):
        content = report.dataset()
        self.assertEqual(len(content["sources"]), 36)
        rows = content["runs"]
        self.assertEqual(
            Counter(r["panel"] for r in rows),
            dict(capture=21, discovery=36, ordinary=6, public=27, diagnostics=12),
        )
        self.assertTrue(all(len(r["calls"]) == r["tools"] for r in rows))
        html = report.render(content)
        self.assertEqual(html, report.REPORT.read_text())
        self.assertEqual(html.count("</script>"), 2)
        self.assertFalse(re.search(r"<script [^>]*src=", html))
        links = re.findall(r'data-run="([0-9a-f]{12})"', html)
        self.assertTrue(links)
        self.assertTrue(set(links) <= {r["id"] for r in rows})
        self.assertEqual(len({row["id"] for row in rows}), 102)
        self.assertFalse(any(r["initial"] for r in rows if r["arm"] == "archive"))

    def test_html_delimiters_stay_data(self):
        self.assertNotIn("</script><iframe", report.render(dict(x="</script><iframe>")))
