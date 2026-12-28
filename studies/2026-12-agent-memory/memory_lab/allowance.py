"""Repeat both review panels with one pooled allowance for the whole session."""

from __future__ import annotations

import argparse
import hashlib
import random
from collections import Counter
from pathlib import Path

from . import historical, transfer, upkeep
from .archive import build
from .backend import LocalQwen, verify
from .measure import paired
from .run import SEEDS, digest, read, save
from .workspace import ROOT

PANELS = ("upkeep", "history")


class Pooled:
    """Change only historical.review's per-turn ceiling. Keep its total budget."""

    def __init__(self, model):
        self.model = model

    def session(self):
        return dict(model=self.model.session(), remaining=3500)

    def complete(self, state, messages, tools, seed, limit):
        remaining = state["remaining"]
        if remaining <= 0 or limit != min(1400, remaining):
            raise ValueError("Unexpected caller's budget")
        raw, meta = self.model.complete(state["model"], messages, tools, seed, remaining)
        if not 0 <= meta["generated"] <= remaining:
            raise ValueError("Over budget")
        state["remaining"] -= meta["generated"]
        return raw, meta


def check_inputs(root, archive, model, binary):
    checkpoint = verify(model)
    engine = digest([binary])
    shared = ["historical", "agent", "backend", "workspace", "run"]
    extras = {
        "history": ["archive", "replay"],
        "upkeep": ["upkeep", "episodes", "grade", "policies", "measure", "transfer"],
    }
    templates = list((ROOT / "templates").glob("*.txt"))
    studies = {}
    for name in PANELS:
        prior = read(root / name / "manifest.json")
        assert prior["checkpoint"] == checkpoint
        assert prior.get("engine", prior.get("binary")) == engine
        files = [ROOT / "memory_lab" / f"{k}.py" for k in shared + extras[name]]
        assert prior["harness"] == digest(files + templates)
        if name == "history":
            assert archive.summary() == prior["history"] and prior["seeds"] == SEEDS[:4]
            assert hashlib.sha256(str(archive.background).encode()).hexdigest() == prior["background"]
        else:
            assert prior["seeds"] == upkeep.SEEDS and prior["effort"] == "low"
        out = root / f"{name}-pooled"
        path = out / "manifest.json"
        config = dict(original=prior, intervention=digest([Path(__file__)]), max_turn=3500)
        if path.exists() and read(path) != config:
            raise ValueError(f"Changed {name} configuration")
        studies[path] = config
    return studies


def run(args):
    root = args.results
    archive = build(args.repo)
    for path, config in check_inputs(root, archive, args.model, args.binary).items():
        path.parent.mkdir(exist_ok=True)
        save(path, config)
    model = Pooled(LocalQwen(args.model, "low"))
    out = root / "upkeep-pooled"
    for i, seed in enumerate(upkeep.SEEDS):
        jobs = [(variant, arm) for variant in upkeep.CURRENT for arm in upkeep.ARMS]
        random.Random(seed).shuffle(jobs)
        for variant, arm in jobs:
            path = out / upkeep.filename(variant, arm, i)
            if not path.exists():
                row = upkeep.trial(model, args.binary, variant, arm, i)
                save(path, row)
                print(path.name, row["stop"], row["seconds"], flush=True)
    historical.experiment(model, archive, args.binary, root / "history-pooled", 4)


def first(row):
    return [(e["name"], e["args"]) for e in row["actions"] if e["turn"] == 0]


def check_pair(before, after):
    for k in ("seed", "initial_head", "inline"):
        assert before[k] == after[k]
    assert before["turns"][0]["input_hash"] == after["turns"][0]["input_hash"]
    for i, row in enumerate((before, after)):
        transfer.check_review(row)
        for turn in row["turns"]:
            assert turn["generated"] <= (1400 if i == 0 else 3500)
        if i == 1 and row["stop"] == "token_cap":
            assert row["output_tokens"] == 3500


def compare(root, name):
    """Compare fixed assignments. Include changed writer histories explicitly."""
    base = root / name
    other = root / (name + "-pooled")
    paths = sorted(p.name for p in base.glob("??-*.json"))
    assert len(paths) == {"upkeep": 32, "history": 36}[name]
    assert paths == sorted(p.name for p in other.glob("??-*.json"))
    pairs = []
    for path in paths:
        a, b = read(base / path), read(other / path)
        check_pair(a, b)
        pairs.append((a, b))

    def stats(rows):
        unique = [r for r in rows if not r.get("reused")]
        return dict(
            **transfer.stats(unique),
            exceeded_prior_turn=sum(any(t["generated"] > 1400 for t in r["turns"]) for r in unique),
        )

    a, b = zip(*pairs)
    return dict(
        logical=len(pairs),
        same_opening_calls=sum(first(x) == first(y) for x, y in pairs),
        changed_handoff=sum(x.get("inherited") != y.get("inherited") for x, y in pairs),
        initial=stats(a),
        pooled=stats(b),
        stops=dict(Counter(x["stop"] + " -> " + y["stop"] for x, y in pairs)),
        final=paired(*[[r["stop"] == "final" for r in rows] for rows in (a, b)]),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repo", type=Path, default=ROOT.parent / "m3m")
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--measure", action="store_true")
    args = p.parse_args()
    if not args.measure:
        run(args)
    for name in PANELS:
        out = args.results / f"{name}-pooled"
        if name == "upkeep":
            save(out / "summary.json", upkeep.summarize(out, 4))
        else:
            _, blind = transfer.analyze(out, 4)
            save(out / "blind.json", blind)
            save(out / "blank.json", {k: dict(supported=None, note="") for k in blind})
        save(out / "comparison.json", compare(args.results, name))
        print("Verified", name, flush=True)


if __name__ == "__main__":
    main()
