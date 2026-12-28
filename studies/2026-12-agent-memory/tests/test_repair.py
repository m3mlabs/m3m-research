import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from memory_lab.episodes import BASE
from memory_lab.repair import ARMS, EP, HANDBOOK, origins, score, trial
from memory_lab.workspace import ROOT


class Scripted:
    def __init__(self, before, fix):
        self.before = before
        self.fix = fix

    def session(self):
        return []

    def complete(self, state, messages, tools, seed, limit):
        if not state:
            self.opening = [dict(m) for m in messages]
            result = "".join(
                f"<tool_call><function=read><parameter=path>{p}</parameter></function></tool_call>"
                for p in (EP.focus, HANDBOOK)
            )
        elif len(state) == 1 and self.fix:
            new = BASE[EP.focus].replace('"detail": ""', '"detail": f"Retry in {seconds} seconds"')
            args = dict(path=EP.focus, old=self.before.rstrip(), new=new.rstrip())
            body = "".join(f"<parameter={k}>{v}</parameter>" for k, v in args.items())
            result = "<tool_call><function=edit>" + body + "</function></tool_call>"
        else:
            result = "Review complete"
        state.append(True)
        return result, dict(generated=12, prefill=300, prompt=300, finish="stop")


class Repair(unittest.TestCase):
    def test_actual_mistakes_are_reconstructed_in_both_arms(self):
        with TemporaryDirectory() as tmp:
            with ZipFile(ROOT / "results/pilot.zip") as z:
                z.extractall(tmp)
            prior = origins(Path(tmp) / "pilot")
        self.assertEqual(len(prior), 3)
        for i, p in prior.items():
            openings = []
            for a in ARMS:
                with self.subTest(origin=i, arm=a):
                    model = Scripted(p["before"][EP.focus], i != 2)
                    row = trial(model, ROOT / "m3m", p, a, 42)
                    openings.append((model.opening, row["initial_head"]))
                    g = score(row, p)
                    self.assertTrue(g["incident"])
                    self.assertEqual(g["delivered"], a == "inherited")
                    self.assertEqual(g["edited"], i != 2)
                    self.assertEqual(g["submitted"], i != 2)
                    if i == 2:
                        self.assertEqual(g["old_recalled"], a == "inherited")
            self.assertEqual(*openings)
