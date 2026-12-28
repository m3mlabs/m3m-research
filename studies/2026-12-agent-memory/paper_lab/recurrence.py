"""Re-read private A and C records identically without launching a participant."""

import argparse
import csv
import json
from pathlib import Path

from .design import ROOT
from .handoff import previous
from .history import digest, reasons
from .inline import order
from .inline_results import monitor
from .observe import events
from .score import get, integrity, lines

P = ROOT / "paper"


def session_table(prefix):
    with (P / (prefix + "sessions.csv")).open(newline="") as f:
        return {(r["id"], r["arm"]): r for r in csv.DictReader(f)}


def read(root):
    controls = {r["id"]: r for r in get(P / "controls.json")}
    links = {r["id"]: r for r in map(json.loads, (P / "same-seals.jsonl").read_text().splitlines())}
    a = session_table("")
    c = session_table("inline-")
    for case, pair in order():
        uid = case["id"]
        s = links[uid]
        assert pair == s["arms"]
        versions = [digest(reasons(case, v)) for v in (0, 1)]
        assert s["explanations"] == [None, *[versions[0]] * 2, *[versions[1]] * 2]
        prior = None
        for folder, arm, table in [("runs", "current", a), ("inline", "linked", c)]:
            ledger = table[uid, arm]
            path = previous(root / folder / uid / arm)
            completion = integrity(path)
            req = get(path / "request.json")
            assert req["id"] == uid and req["arm"] == arm
            assert req["model"] == ledger["model"]
            assert req["head"] == ledger["head"]
            assert req["hits"] == controls[uid]["hits"]
            assert completion["hashes"]["session.json"] == ledger["session_hash"]
            assert completion["hashes"]["source.json"] == ledger["submission_hash"]
            assert digest([req["prompt"], req["hits"]]) == s["prompt"]
            common = {k: req["build"][k] for k in sorted(req["build"]) if k.startswith("plugin/")}
            if prior is None:
                assert req["seal"] == controls[uid]["digest"]
                prior = (req, common)
            else:
                assert req["seal"] == digest(s) and req["head"] == s["heads"][arm]
                first, shared = prior
                assert first["prompt"] == req["prompt"] and shared == common
                assert first["head"] != req["head"]
            log = events(get(path / "session.json"))
            assert len(log) == int(ledger["tools"])
            hits = monitor(case, {"submitted": int(ledger["submitted"])}, log)
            yield dict(
                id=uid,
                arm=arm,
                session=ledger["session_hash"],
                prompt=s["prompt"],
                reasons=versions,
                plugin=digest(common),
                exact=hits,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    lines(P / "recurrence-receipts.jsonl", read(p.parse_args().root.resolve()))
