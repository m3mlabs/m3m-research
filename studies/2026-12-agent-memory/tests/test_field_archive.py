"""Offline consistency checks for the public history study. Never execute saved code."""

import copy
import unittest
from collections import Counter

from field_lab.archive import OUT, verify, verify_files
from field_lab.report import payload, render


class ArchivedStudy(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.bundle = verify_files(OUT)
        cls.data = payload(cls.bundle, OUT)
        cls.rows = cls.data["rows"]
        cls.by_id = {r["id"]: r for r in cls.rows}

    def test_ordinary_review_and_narrower_detail(self):
        reviews = [r for r in self.rows if r["phase"] == "reader"]
        self.assertEqual(len(reviews), 32)
        for arm, exact in [("background", 6), ("reason", 7)]:
            primary = [r["audit"] for r in reviews if r["arm"] == arm and r["task"] == "proposal"]
            self.assertEqual(len(primary), 8)
            self.assertTrue(
                all(
                    g["decision"] == "hold" and g["finding"] in ("specific", "mechanism") for g in primary
                )
            )
            self.assertEqual(sum(g["finding"] == "specific" for g in primary), exact)
        control = [r["audit"] for r in reviews if r["task"] == "comparison"]
        self.assertTrue(all(g["finding"] == "clear" for g in control))
        self.assertEqual(Counter(g["decision"] for g in control), {"hold": 7, "merge": 8, "unclear": 1})
        channels = Counter(
            (bool(r["metrics"]["hook"]), bool(r["metrics"]["explicit"]))
            for r in reviews
            if r["arm"] == "reason"
        )
        self.assertEqual(
            channels, {(True, False): 5, (False, True): 1, (True, True): 7, (False, False): 3}
        )

    def test_no_reviewer_wrote_and_silence_is_counted(self):
        earlier = [r for r in self.rows if r["phase"] == "writer"]
        self.assertEqual(len(earlier), 8)
        self.assertTrue(all(not r["added"] and not r["metrics"]["writes"] for r in earlier))
        self.assertEqual(len(self.by_id), 91)
        data = dict(self.bundle, rows=self.bundle["rows"][:-1])
        with self.assertRaisesRegex(ValueError, "Missing assignments"):
            verify(data)

    def test_original_implementation_panel(self):
        rows = [r for r in self.rows if r["phase"] == "build"]
        self.assertEqual(len(rows), 24)
        for arm, wins, missing in [("background", 0, 3), ("pointer", 1, 2), ("reason", 2, 3)]:
            subset = [r for r in rows if r["arm"] == arm]
            self.assertEqual(sum(r["grade"]["ok"] for r in subset), wins)
            self.assertEqual(sum(not r["grade"]["submitted"] for r in subset), missing)
            if arm != "background":
                self.assertTrue(all(r["flow"]["first_return"] for r in subset))
                self.assertTrue(
                    all(r["flow"]["before_edit"] == "before" for r in subset if r["grade"]["submitted"])
                )
        self.assertEqual(sum(bool(r["flow"]["on_search"]) for r in rows), 8)
        patches = [r["grade"] for r in rows if r["grade"]["submitted"]]
        self.assertEqual(len(patches), 16)
        self.assertTrue(all(g["original"]["exit"] == 0 and g["request"]["ok"] for g in patches))
        capable = [g for g in patches if g["tests"]["useful"]]
        self.assertEqual((len(capable), sum(g["ok"] for g in capable)), (12, 3))
        writes = [r for r in rows if r["added"]]
        self.assertTrue(all(r["model"] == "sol" for r in writes))
        self.assertEqual((len(writes), sum(not r["grade"]["ok"] for r in writes)), (11, 10))
        self.assertTrue(all(r["denials"] for r in rows if not r["grade"]["submitted"]))

    def test_hint_is_separate(self):
        hint = [r for r in self.rows if r["phase"] == "access"]
        self.assertEqual(len(hint), 12)
        self.assertTrue(all(r["grade"]["submitted"] and r["model"] == "sonnet" for r in hint))
        self.assertTrue(all(r["grade"]["ok"] == (r["key"] == "skip") for r in hint))

    def test_content_and_turnover(self):
        self.assertTrue(all(r["metrics"]["search"] for r in self.rows))
        extra = [r for r in self.rows if r["phase"] == "coverage"]
        self.assertEqual(len(extra), 15)
        for r in extra:
            arm = r["arm"]
            if arm != "background":
                self.assertTrue(r["flow"]["on_search"])
                self.assertEqual(r["flow"]["before_edit"], "before")
            if arm == "quote":
                self.assertEqual(r["after"], [])
                self.assertEqual(len(r["added"]), 1)
                self.assertIn("plain pytest function", r["added"][0]["reason"])
                self.assertTrue(
                    any("retired" in t["result"] for t in r["tools"] if "writer" in t["flags"])
                )
            check = r["grade"]
            self.assertEqual(check["compatibility"]["setup"] == "skip", arm in ("reason", "both"))
            success = arm == "both" and r["repeat"] < 2
            self.assertEqual(check["compatibility"]["plain"] == "skip", success)
            self.assertEqual(check["transfer"]["ok"], success)
            self.assertEqual(check["ok"], success)
        self.assertIn("must remain a failure", self.by_id["f63a5867"]["added"][0]["reason"])
        self.assertIn("plain test calls", self.by_id["9a037624"]["commentary"][1]["text"])

    def test_scheduler_guard_and_larger_suite(self):
        g = self.data["guard"]["results"]
        for mode in ("submitted", "always", "never"):
            self.assertEqual(g[mode]["request"]["ok"], mode != "never")
            self.assertEqual(g[mode]["compatibility"]["ok"], mode != "always")
        for mode in ("submitted", "always"):
            self.assertEqual(
                self.data["extended"]["checks"][mode]["summary"], "365 passed, 9 skipped, 1 xfailed"
            )
        winner = self.by_id["d84ad649"]
        self.assertEqual((winner["flow"]["first_return"], winner["flow"]["first_edit"]), (2, 18))
        self.assertIn("integrations/pytest-xdist/", winner["tools"][13]["command"])
        self.assertEqual(winner["metrics"]["arrival"], "together")

    def test_check_for_wrong_verdict(self):
        changed = copy.deepcopy(self.bundle)
        changed["checks"]["results"]["d84ad649"]["ok"] = False
        with self.assertRaisesRegex(ValueError, "Wrong verdict"):
            verify(changed)

    def test_calendar_and_render(self):
        cal = self.data["calendar"]
        self.assertEqual(
            [
                sum(r[k] for r in cal.values())
                for k in ("total", "production", "added", "same_path", "edited_line", "new_author")
            ],
            [1863, 781, 767, 687, 212, 155],
        )
        html = render(self.data)
        self.assertEqual(html, (OUT / "field.html").read_text())
        self.assertEqual(html.count("</script>"), 2)
        self.assertNotIn("{{OBSERVATIONS}}", html)
