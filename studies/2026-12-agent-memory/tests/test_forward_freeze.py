import copy
import unittest

from forward_lab.continuation import reduce_attempt
from forward_lab.freeze import check_reference, selection, token
from forward_lab.reference import CHOICES
from forward_lab.setup import sample
from native_lab.clients import MODELS


def response():
    return {
        "kind": "result",
        "usage": {
            "input_tokens": 23,
            "output_tokens": 12,
            "cache_read_input_tokens": 11,
            "cache_creation_input_tokens": 12,
        },
        "permission_denials": [],
        "num_turns": 2,
        "result": "first",
        "is_error": False,
    }


def successful():
    return dict(
        trace=[
            {"kind": "init", "model": MODELS["sonnet"]},
            {"kind": "tool_results", "results": [{"preview": "running in background"}]},
            response(),
            {"kind": "init", "model": MODELS["sonnet"]},
            dict(response(), result="second"),
        ],
        model="sonnet",
        requested=MODELS["sonnet"],
        rc=0,
        hooks=[dict(event="SessionStart", hook="")],
    )


class TestContinuation(unittest.TestCase):
    def test_sums_usage_but_keeps_assessment_and_followup(self):
        row = reduce_attempt(successful())
        self.assertEqual((row["input"], row["output"], row["calls"]), (92, 24, 4))
        self.assertEqual((row["answer"], row["followups"]), ("first", ["second"]))

    def test_no_silent_recovery_of_error_or_extra_session(self):
        t = successful()
        t["trace"][-1]["is_error"] = True
        with self.assertRaises(ValueError):
            reduce_attempt(t)
        t = successful()
        t["hooks"].append(t["hooks"][0])
        with self.assertRaises(ValueError):
            reduce_attempt(t)
        t = successful()
        t["trace"][1]["results"][0]["preview"] = "finished"
        with self.assertRaises(ValueError):
            reduce_attempt(t)


class TestReference(unittest.TestCase):
    def test_exact_scope(self):
        self.assertEqual(set(sample()), set(CHOICES))
        self.assertEqual(sum(bool(c["spans"]) for c in CHOICES.values()), 23)
        self.assertEqual(sum(len(c["spans"]) for c in CHOICES.values()), 81)
        for choice in CHOICES.values():
            self.assertTrue(choice["scope"])
            self.assertNotEqual(bool(choice["reason"]), bool(choice["abstained"]))
            self.assertEqual(bool(choice["reason"]), bool(choice["spans"]))
            self.assertEqual(len(set(choice["spans"])), len(choice["spans"]))

    def test_resolution(self):
        s = dict(path="info", start=1, end=1, resolution="resolved")
        self.assertEqual(selection(s), "info:1")
        self.assertEqual(selection(dict(s, end=9)), "info:1-9")
        with self.assertRaises(ValueError):
            selection(dict(s, resolution="broken"))

    def test_commitment_sensitive_to_links(self):
        r = dict(
            case=1,
            arm="checked",
            initial=[],
            after=[],
            snapshot={},
            prior="p",
            saved="s",
            choice=CHOICES[1],
        )
        check_reference(r)
        s = copy.deepcopy(r)
        s["after"] = [dict(id="ABC", reason="text", spans=[{"path": "src"}])]
        self.assertNotEqual(token(r), token(s))
        with self.assertRaises(ValueError):
            check_reference(s)
        different = copy.deepcopy(s)
        different["after"][0]["spans"][0]["path"] = "other"
        self.assertNotEqual(token(s), token(different))
