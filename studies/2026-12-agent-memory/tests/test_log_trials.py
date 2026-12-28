import unittest

from forward_lab.archive import load
from forward_lab.read import origins
from log_lab.archive import (
    ARMS,
    CASE,
    LINKED,
    MODELS,
    assignments,
    interventions,
    rank,
    request,
    review_file,
    schedule,
)
from log_lab.trials import validate


class NativeDesign(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.m = origins(load())
        cls.tasks = assignments()

    def test_each_model_gets_every_task_and_balanced_position(self):
        self.assertEqual(set(self.tasks), {3, 4, 5, 6, 8, 13, 17, 20})
        for model in MODELS:
            seq = list(schedule(model))
            self.assertEqual(len(seq), 19)
            self.assertEqual(
                {i for i, arm, k in seq[:7] if (arm, k) == ("capture", 0)}, set(self.tasks) - {CASE}
            )
            for arm in ARMS:
                positions = [j for j, (_, a, _) in enumerate(seq) if arm == a]
                self.assertEqual(sum(positions), 25)
                self.assertEqual([(i, k) for i, a, k in seq if a == arm], [(CASE, 0), (CASE, 1)])

    def test_no_invitation_or_changed_claude_request(self):
        for i, t in self.tasks.items():
            for arm in ["capture"] if i != CASE else list(ARMS):
                if arm == "ranked":
                    continue
                q = request(t, "sonnet", arm, None)
                self.assertEqual(q, request(t, "opus", arm, None))
                self.assertNotIn("m3m", q)
                self.assertNotIn("chain", q)
                self.assertNotIn(t["commit"], q)

    def test_single_statement_on_identical_selections(self):
        r = self.m[CASE, "asked"]
        texts, spans = interventions(self.m)
        self.assertIn(review_file(r), texts["pointer"])
        self.assertNotIn("chain", texts["pointer"])
        self.assertIn(texts["excerpt"], r["answer"])
        self.assertEqual(len(spans), 2)
        for arm in LINKED:
            rows = r["initial"] + [dict(id="test", reason=texts[arm], spans=spans)]
            validate(rows, self.m, arm, CASE)
            with self.assertRaises(ValueError):
                validate(rows, self.m, "logs", CASE)

    def test_lexical_ranking_length_weight_and_ties(self):
        docs = {"a": "a long unrelated review about tests", "d": "Tests", "b": "tests", "c": "together"}
        ranking = rank("TESTS?", docs)
        self.assertEqual([p for p, _ in ranking], ["b", "d", "a", "c"])
        self.assertEqual(ranking, rank("Tests tests", docs))
        self.assertEqual(ranking[-1][1], 0)
