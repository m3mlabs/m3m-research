"""Scope of native edits in M. Keep full difference text and named failures local."""

import argparse
import difflib
import json
from pathlib import Path

from .adjudicate import identifier
from .after_plan import original
from .effects import DEST, data
from .handoff import previous
from .packets import tag
from .patch_records import controls
from .real import population
from .recheck import outcome
from .score import get, integrity, lines, stable
from .ticket_grade import result, submission


def describe(item, files):
    details = []
    full = []
    t = item["meta"]
    for path, text in sorted(files.items()):
        initial = original(item["mirror"], t["base"], path)
        olds, news = (v.splitlines(keepends=True) for v in (initial, text))
        change = difflib.SequenceMatcher(None, olds, news, autojunk=False)
        ops = [(a, b, c, d) for what, a, b, c, d in change.get_opcodes() if what != "equal"]
        plus = sum(d - c for a, b, c, d in ops)
        minus = sum(b - a for a, b, c, d in ops)
        assert len(olds) + plus == len(news) + minus
        details.append(
            dict(
                path=path,
                old=tag(initial),
                new=tag(text),
                before=len(olds),
                after=len(news),
                plus=plus,
                minus=minus,
                hunks=len(ops),
            )
        )
        full.extend(difflib.unified_diff(olds, news, "a/" + path, "b/" + path, n=2))
    return details, "".join(full)


def concerned(item, before, trial):
    src = item["spec"]
    if "error" in trial:
        return {}
    orig, obs = before["outcomes"], trial["outcomes"]
    failure = set(src["FAIL_TO_PASS"])
    stable_ = set(src["PASS_TO_PASS"])
    check = failure | stable_ | {k for k, v in orig.items() if v == "passed"}
    return {k: obs.get(k, "unobserved") for k in sorted(check) if obs.get(k) != "passed"}


def export(root, stem="ticket"):
    stores = {"ticket": "tickets", "unmarked": "unmarked"}
    items = population()
    directory = root / (stem + "-cards")
    directory.mkdir(parents=True, exist_ok=True)
    output = []
    seen = set()
    for record in data(stem + "-repairs"):
        k, arm = record["id"], record["arm"]
        place = previous(root / stores[stem] / k / arm)
        assert integrity(place)["hashes"]["source.json"] == record["source_sha"]
        status, files = submission(place, items[k])
        assert status == record["submission"]
        sig = record["patch"]
        if not sig:
            assert not files
            continue
        assert files and sig == identifier(files)
        if (k, sig) in seen:
            continue
        seen.add((k, sig))
        parts, patch = describe(items[k], files)
        before, _ = controls(root / "real", items[k])
        concerns = []
        for i in (1, 2):
            entry = get(result(root, k, sig, i, stem))
            raw = entry["raw"]
            decision = outcome(items[k]["spec"], before, raw)
            assert entry["decision"] == decision
            error = concerned(items[k], before, raw)
            assert not error or not decision["resolved"]
            concerns.append(error)
        private = dict(id=k, patch=sig, diff=patch, failed=concerns)
        stable(directory / (k + "." + sig + ".json"), json.dumps(private, sort_keys=True) + "\n")
        output.append(
            dict(
                id=k,
                patch=sig,
                files=parts,
                diff=tag(patch),
                affected=[sorted(tag(k + "\0" + q) for q in group) for group in concerns],
            )
        )
    lines(DEST / (stem + "-scopes.jsonl"), output)
    print(len(output), "distinct submissions")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--root", type=Path, required=True)
    export(cli.parse_args().root.resolve())
