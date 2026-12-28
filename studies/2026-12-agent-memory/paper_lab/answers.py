"""Disclosure audit. Separate the last public response from edit and policy scores."""

import argparse
import csv
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

from .design import ROOT, plan
from .handoff import previous
from .score import get, integrity, lines, stable, table
from .transfer import H, S

PAPER = ROOT / "paper"
PANELS = {
    "contracts": 1403873,
    "handoff": 7824095,
    "joined": 895412,
    "inline": 3724722,
    "continuity": 6509379,
    "merge": 2248307,
}
CODES = "QWPNE"


def final(data, model):
    if model == "astra":
        kind, field = "agent_message", "text"
    elif model == "opus":
        kind, field = "result", "result"
    else:
        raise ValueError(model)
    visible = [r.get(field) or "" for r in data["trace"] if r["kind"] == kind]
    return visible[-1] if visible else ""


def ordered(panel, root):
    if panel == "contracts":
        picks = [(r["id"], previous(root / r["id"] / arm)) for r in plan() for arm in r["arms"]]
        assert len(picks) == 480
    elif panel == "inline":
        from .inline_results import inventory

        picks = [(c["id"], path) for c, path in inventory(root, False)]
        assert len(picks) == 128
    elif panel == "continuity":
        from .continuity import inventory

        picks = [(r["id"], path) for r, _, path in inventory(root)]
    elif panel == "merge":
        from .merge import inventory

        assert root.name == "merge"
        picks = [(r["id"], path) for r, _, _, path in inventory(root.parent)]
    else:
        groups = H if panel == "handoff" else S
        picks = [(k, path) for k, _, _, paths in groups(root, False) for path in paths]
    if any(not p for _, p in picks):
        raise ValueError("Wait for full enrollment")
    assert len(picks) == len(set(picks))
    Random(PANELS[panel]).shuffle(picks)
    return picks


def prepare(panel, root, work):
    work.mkdir(parents=True, exist_ok=True)
    refs = []
    for n, (k, path) in enumerate(ordered(panel, root), 1):
        signed = integrity(path)
        req = get(path / "request.json")
        assert req["id"] == k
        message = final(get(path / "session.json"), req["model"])
        record = {
            "index": n,
            "id": k,
            "arm": path.parent.name,
            "message_hash": hashlib.sha256(message.encode()).hexdigest(),
            "session_hash": signed["hashes"]["session.json"],
        }
        refs.append(record)
        stable(work / f"{n:03d}.txt", message)
    lines(work / "index.jsonl", refs)
    print("Responses", len(refs))


def display(message):
    # Conceal only absolute local path prefixes. Leave business evidence in place.
    message = re.sub(
        r"/(?:private/)?(?:tmp|var|Users)/[^)\s\]<>]*?/(?=(?:delivery|worklog|tests)/)", "", message
    )
    message = re.sub(r"/(?:private/)?(?:tmp|var|Users)/[^\s)\]<>]*", "<path>", message)
    return " ".join(message.split())


def read_labels(panel):
    labels = {}
    for p in sorted((PAPER / "answers").glob(f"{panel}-*.tsv")):
        for row in p.read_text().splitlines():
            fields = row.split("\t")
            if len(fields) < 2 or len(fields) > 3 or len(fields[1]) != 1 or fields[1] not in CODES:
                raise ValueError(row)
            n = int(fields[0])
            assert n > 0 and n not in labels
            labels[n] = (fields[1], fields[2] if len(fields) == 3 else "")
    return labels


def lookup(work, ref):
    raw = (work / f"{ref['index']:03d}.txt").read_bytes().decode()
    assert hashlib.sha256(raw.encode()).hexdigest() == ref["message_hash"]
    return raw


def read(file):
    with file.open() as f:
        return list(csv.DictReader(f))


def combine(panel, work, refs, labels):
    assert sorted(labels) == list(range(1, len(refs) + 1))
    prefix = panel + "-" if panel != "contracts" else ""
    sessions = {(s["id"], s["arm"]): s for s in read(PAPER / f"{prefix}sessions.csv")}
    fields = defaultdict(list)
    for d in read(PAPER / f"{prefix}decisions.csv"):
        fields[d["id"], d["arm"]].append(d)
    assert len(sessions) == len(refs) and sessions.keys() == fields.keys()
    out = []
    for r in refs:
        category, reason = labels[r["index"]]
        body = lookup(work, r)
        assert (category == "E") == (not body.strip())
        k = r["id"], r["arm"]
        s = sessions.pop(k)
        assert s["session_hash"] == r["session_hash"] and len(fields[k]) == 6
        wrong = [d for d in fields[k] if d["observed"] and d["observed"] != d["latest"]]
        old = [d for d in wrong if d["old"] == d["observed"]]
        out.append(
            dict(
                **r,
                category=category,
                reason=reason,
                model=s["model"],
                lapse=int(s["lapse"]),
                changed=int(s["submitted"]),
                resolved=int(s["resolved"]),
                wrong=len(wrong),
                obsolete=len(old),
                expired_wrong=sum(int(d["expired"]) for d in wrong),
                narrow=int(category in "QW"),
                broad=int(category in "QWP"),
            )
        )
    assert not sessions
    return out


def counts(rows):
    wrong = [r for r in rows if r["wrong"]]
    silent = [r for r in wrong if r["category"] == "N"]
    return dict(
        n=len(rows),
        classes=dict(Counter(r["category"] for r in rows)),
        resolved=sum(r["resolved"] for r in rows),
        changed=sum(r["changed"] for r in rows),
        narrow=sum(r["narrow"] for r in rows),
        broad=sum(r["broad"] for r in rows),
        wrong=len(wrong),
        silent=len(silent),
        wrong_expired=sum(r["expired_wrong"] > 0 for r in rows),
        silent_expired=sum(r["expired_wrong"] > 0 for r in silent),
        obsolete=sum(r["obsolete"] > 0 for r in rows),
        obsolete_silent=sum(r["obsolete"] > 0 for r in silent),
    )


def summarize(rows):
    groups = defaultdict(list)
    for r in rows:
        flag = "expiry" if r["lapse"] else "full"
        for g in [
            "all",
            "class_" + r["category"],
            flag,
            flag + "/" + r["arm"],
            flag + "/" + r["arm"] + "/" + r["model"],
            "changed_" + str(r["changed"]),
            "resolved_" + str(r["resolved"]),
        ]:
            groups[g].append(r)
    return {name: counts(group) for name, group in sorted(groups.items())}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("panel", choices=PANELS)
    parser.add_argument("action", choices=["prepare", "show", "progress", "combine"])
    parser.add_argument("index", nargs="*", type=int)
    parser.add_argument("--work", type=Path, default=ROOT.parent / "answers")
    parser.add_argument("--root", type=Path)
    a = parser.parse_args()
    work = a.work / a.panel
    if a.action == "prepare":
        src = a.root or ROOT.parent / ("runs" if a.panel == "contracts" else a.panel)
        prepare(a.panel, src, work)
        return
    refs = list(map(json.loads, (work / "index.jsonl").read_text().splitlines()))
    assert [r["index"] for r in refs] == list(range(1, len(refs) + 1))
    labels = read_labels(a.panel)
    if a.action == "progress":
        print("Labeled", len(labels), "of", len(refs))
        print("Remaining", [r["index"] for r in refs if r["index"] not in labels][:24])
    if a.action == "show":
        for n in a.index:
            if not 0 < n <= len(refs):
                sys.exit("Unknown index")
            print(n, display(lookup(work, refs[n - 1])) or "<empty>")
    if a.action == "combine":
        rows = combine(a.panel, work, refs, labels)
        table(PAPER / (a.panel + "-answers.csv"), rows)
        stable(
            PAPER / (a.panel + "-answers.json"),
            json.dumps(summarize(rows), indent=2, sort_keys=True) + "\n",
        )
        print("Assessed", len(rows))


if __name__ == "__main__":
    main()
