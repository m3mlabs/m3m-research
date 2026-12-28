"""Reconcile all readings with the earlier search, including off-path evidence."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

if __package__:
    from .upkeep_calendar import validate
    from .upkeep_frame import P, read, sha, tsv
else:
    from upkeep_calendar import validate
    from upkeep_frame import P, read, sha, tsv


def labels():
    plans = list(validate())
    coded = tsv("upkeep.tsv")
    assert len(plans) == len(coded) == 37
    for (t, text, terms, d), (n, state, tags, note) in zip(plans, coded):
        assert str(t["n"]) == n and state in {"K", "U", "A"} and note.endswith(".")
        assert all(r["inspect"] for r in d["events"])
        flags = {}
        for tag in tags.split(",") if tags != "-" else []:
            label = re.fullmatch(r"(o?)([1-9]\d*)([CBR])([!?^]?)([dfam])([1-9]\d*)", tag)
            outside, j, kind, action, src, line = label.groups()
            v = d["outside" if outside else "events"][int(j) - 1]
            assert not outside or src in "am"
            assert not action or kind in "BR"
            if src == "d":
                assert 5 <= int(line) < v["lines"]
            assert v["pos"] not in flags and (not v["returning"] or kind == v["returning"])
            flags[v["pos"]] = dict(
                n=t["n"],
                label=tag,
                source=src,
                line=int(line),
                revision=v["rev"],
                ordinal=int(j),
                path=not outside,
                pos=v["pos"],
                kind=kind,
                action=action,
            )
        for v in d["events"] + d["outside"]:
            if v["returning"]:
                assert flags[v["pos"]]["kind"] == v["returning"]
        assert Counter(x["action"] for x in flags.values())["!"] <= 1
        if state == "A":
            assert any(x["action"] == "!" for x in flags.values())
        yield t, d, flags, state, note


def check(private):
    records = iter(read(P / "upkeep-evidence.jsonl"))
    summary = Counter()
    for t, d, flags, state, note in labels():
        if private:
            path = private / "questions" / "channels" / "upkeep" / (str(t["n"]) + ".jsonl")
            data, cards = read(path)
            assert data == d and len(cards) == len(d["events"])
        summary.update(reports=1, visits=len(d["events"]), outside=len(d["outside"]))
        for j, v in enumerate(d["events"]):
            for k in ("digest", "subject", "card"):
                assert re.fullmatch("[0-9a-f]{64}", v[k])
            assert len(v["show"]) <= 2 and len(v["show"]) <= v["changed"]
            if private:
                card = cards[j]
                assert v["card"] == sha(json.dumps(card))
                assert v["show"] == [i for i, s in card[1]]
        for pos, x in sorted(flags.items()):
            summary.update([x["kind"], x["action"] or "no_action"])
            proof = next(records)
            assert all(proof[k] == z for k, z in x.items())
            assert proof["extent"] >= x["line"] and re.fullmatch("[0-9a-f]{64}", proof["hash"])
            if x["source"] == "d":
                assert proof["extent"] == d["events"][x["ordinal"] - 1]["lines"]
    assert not list(records) and summary["visits"] == 1928
    print(dict(summary))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--private", type=Path)
    check(p.parse_args().private)
