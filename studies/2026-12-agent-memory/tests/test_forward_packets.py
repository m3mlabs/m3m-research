import unittest

from forward_lab.archive import OUT
from forward_lab.crossover import comparison
from forward_lab.mapping import read
from forward_lab.read import tasks
from forward_lab.reader_archive import change, packet, restore, version
from forward_lab.versions import ledger


class Packets(unittest.TestCase):
    def test_changes(self):
        for old, new in [
            (None, "new"),
            ("", None),
            ("same\nline\n", "same\n\nline\n"),
            ("one\ntwo\nthree\nfour", "1\ntwo\nthree\n"),
            ("雪\n🌰", "水\n\n🌰"),
            ("one\n", "one"),
        ]:
            data = change(old, new)
            self.assertEqual(new, restore(old, data))
            with self.assertRaises(ValueError):
                restore("different", data)

    def test_packet(self):
        entries = [
            dict(id="blind", case=3, arm="asked", model="named", answer="omit", delta={"x": "edit"}),
            dict(id="other", case=7, arm="asked", model="named", answer="advice", delta={}),
        ]
        by_case = {r["case"]: r for r in packet(entries, tasks())}
        self.assertEqual(set(by_case[3]), {"case", "id", "criteria", "delta"})
        self.assertEqual(set(by_case[7]), {"case", "id", "criteria", "answer"})

    def test_same_task_one_vote(self):
        self.assertEqual([k for k, v in read().items() if v["task"]], [r["case"] for r in tasks()])
        self.assertEqual(sum(bool(v["related"]) for v in read().values()), 11)
        with self.assertRaises(ValueError):
            comparison([self.record("sol")])
        with self.assertRaises(ValueError):
            comparison([self.record("sol"), self.record("sol")])
        self.assertEqual(comparison([self.record("sol"), self.record("sonnet")])["neither"], 1)

    @staticmethod
    def record(model):
        return dict(
            model=model,
            case=1,
            order=2,
            arm="asked",
            snapshot=dict(project="black", production=True),
            tools=[],
            initial=[],
            after=[],
            events=[],
            denials=[],
            input=1,
            output=2,
            cache_read=0,
        )

    def test_version(self):
        rows = [dict(kind="init", claude_code_version="3.0"), dict(kind="result")]
        self.assertEqual(version(rows), "3.0")
        with self.assertRaises(ValueError):
            version(rows + [dict(kind="init", claude_code_version="4.0")])
        if (OUT / "forward-builds.csv").exists():
            builds = ledger()
            self.assertEqual(len(builds), 72)
            self.assertEqual(sum(v == "2.1.354" for v in builds.values()), 25)
