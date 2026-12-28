"""Export only selector locations for the issue repairs whose outcomes disagree."""

import argparse
import json
from pathlib import Path

from .effects import DEST, data
from .packets import tag
from .recheck import post_path
from .score import get, lines


def export(root):
    folder = root / "real"
    split = {r["id"] for r in data("thread-effects") if int(r["changed"])}
    evidence = {}
    for row in data("triage-repairs"):
        k, sig = row["id"], row["patch"]
        if k not in split or not sig or int(row["resolved"]):
            continue
        original = get(post_path(folder, k, sig))
        trial = get(folder / "locations/triage" / f"{k}.{sig}.json")
        locations = trial.pop("locations", {})
        digest = tag(json.dumps(original, sort_keys=True))
        assert digest == row["first_hash"]
        failures = {
            name: locations.get(name, [])[:2]
            for name, status in trial.get("outcomes", {}).items()
            if status == "failed"
        }
        assert set(locations).issubset(failures)
        item = dict(
            id=k,
            patch=sig,
            original=digest,
            diagnostic=tag(json.dumps(trial, sort_keys=True)),
            same=trial == original,
            failed=failures,
        )
        assert evidence.setdefault((k, sig), item) == item
    lines(DEST / "thread-sites.jsonl", [evidence[k] for k in sorted(evidence)])
    print(len(evidence), "edits", sum(not row["same"] for row in evidence.values()), "differences")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--root", required=True, type=Path)
    export(cli.parse_args().root.resolve())
