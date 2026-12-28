import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from field_lab.history import pack
from forward_lab.read import blocks, check_start, index, open_trial, origins, prompt, representative
from forward_lab.setup import ROOT, workspace
from forward_lab.write import base, folder
from native_lab.evidence import records
from native_lab.world import command, isolated

CLI = ROOT / ".cache/native-0.1.2/target/debug/m3m"


class TestArms(unittest.TestCase):
    def test_shared_omissions(self):
        tasks = [
            dict(case=k, commit="a" + str(k), kind="code", request="change the behavior") for k in [1, 2]
        ]
        rows = [
            dict(
                case=k,
                arm=arm,
                events=[] if (arm == "usual" or (arm == "checked" and k == 1)) else [1],
                initial=[],
                after=[],
            )
            for k in [1, 2]
            for arm in ("usual", "asked", "checked")
        ]
        jobs = blocks(tasks, rows, "sol")
        self.assertCountEqual(
            jobs, [(1, "omit"), (1, "asked"), (2, "omit"), (2, "asked"), (2, "checked")]
        )
        self.assertEqual(jobs, blocks(tasks, rows, "sol"))
        self.assertEqual(len({i for i, _ in jobs[:2]}), 2)
        mapping = origins(rows)
        self.assertEqual(representative(mapping, 1, "usual"), "omit")
        mapping[1, "usual"]["after"] = [1]
        with self.assertRaises(ValueError):
            representative(mapping, 1, "usual")
        with self.assertRaises(ValueError):
            index([tasks[0], dict(tasks[1], commit="a1")])
        self.assertNotIn("m3m", prompt(tasks[0], "sol"))
        self.assertIn("standalone", prompt(tasks[0], "sonnet"))

    @unittest.skipUnless(CLI.exists(), "Requires the isolated release engine")
    def test_later_recall_survives_a_move_without_the_solution(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp).resolve()
            repo = root / "example.git"
            repo.mkdir()
            env = isolated(root / "fixture")

            def commit(name, body):
                (repo / name).write_text(body)
                command(repo, env, "git", "add", name)
                command(repo, env, "git", "commit", "-qm", "A concrete change in " + name)
                return command(repo, env, "git", "rev-parse", "HEAD").strip()

            command(repo, env, "git", "init", "-q", "-b", "main")
            for k in range(20):
                commit(f"policy_{k}.py", f"deadline_for_existing_jobs_{k} = 23\n")
            earlier = commit("rules.py", "retry_count_for_new_imports = 1\n")
            parent = commit("rules.py", "# new release\nretry_count_for_new_imports = 1\n")
            solution = commit("rules.py", "# new release\nretry_count_for_new_imports = 2\n")
            a = SimpleNamespace(out=root / "data", source=root, cache=root / "packs", cli=CLI)
            a.cache.mkdir()
            for revision in (earlier, parent):
                pack(repo, a.cache, revision)
            entry = {1: dict(project="example", commit=earlier, production=True)}
            task = dict(case=1, commit=solution)
            reason = "Matching this value avoids running two import attempts. Check the upstream caller before increasing it."
            with (
                patch("forward_lab.setup.sample", return_value=entry),
                patch("forward_lab.read.sample", return_value=entry),
            ):
                with workspace(a, 1) as w:
                    prior = w.save_store(base(a.out, 1))
                    w.m3m("link", "rules.py:1", "--reason", reason)
                    after = records(w.facts())
                    saved = w.save_store(folder(a.out, 1, "usual") / "saved")
                    mapping = {
                        (1, "usual"): dict(initial=w.initial, after=after, prior=prior, saved=saved)
                    }
                for arm in ("usual", "omit"):
                    with open_trial(a, mapping, task, arm) as later:
                        check_start(later, mapping, task, arm)
                        self.assertEqual(later.head, parent)
                        self.assertEqual(reason in later.m3m("lookup", "rules.py:2"), arm == "usual")
                        self.assertEqual(later.git("rev-list", "--all", "--count").strip(), "22")
