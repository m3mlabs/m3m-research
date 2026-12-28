"""K follow-up. Hold the release job constant and transport only a real K store."""

import argparse
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from random import Random

from .collect import allocate, fingerprint, receipt, sha
from .effects import DEST, data
from .handoff import copy_store, previous
from .history import archive, briefing, digest
from .ownership import FRAME, schedule
from .score import get, integrity, lines
from .workspace import materials, setup

ARMS = ("routine", "named")
CLOSE = datetime(2026, 12, 23, 11, 35, tzinfo=timezone.utc)
PLAN = DEST / "continuity.jsonl"


def order(initial=False):
    assignments = schedule()
    assert get(DEST / "ownership.json") == assignments
    groups = {}
    for row in assignments:
        k = row["id"]
        groups.setdefault((FRAME[k]["domain"], row["start"]), []).append(k)
    assert len(groups) == 16 and {len(x) for x in groups.values()} == {4}
    rng = Random(528948)
    for key in sorted(groups):
        groups[key].sort()
        rng.shuffle(groups[key])
    result = []
    for i in range(4):
        batch = [(groups[pair][i], pair[1]) for pair in sorted(groups)]
        rng.shuffle(batch)
        for k, start in batch:
            arms = list(ARMS)
            rng.shuffle(arms)
            result.append(dict(id=k, start=start, arms=arms, round=i + 1))
    assert len(result) == len({r["id"] for r in result}) == 64
    if not initial:
        assert PLAN.exists()
    lines(PLAN, result)
    return result


def submitted(folder):
    files = {str(f.relative_to(folder)): sha(f) for f in sorted(folder.rglob("*")) if f.is_file()}
    assert {"log/store.sqlite3", "log/records.sqlite3"} <= files.keys()
    return digest(files)


def restore(w, folder):
    replica = folder / "carry" / "replica"
    stamp = submitted(replica)
    new = Path(w.env["M3M_STORE"])
    assert new.parent == w.root / "editor"
    new.rename(w.root / "unused")
    copy_store(replica, new)
    assert stamp == submitted(new)
    return stamp


def inputs(k):
    c = FRAME[k]
    docs = archive(c)
    question, hits, _ = briefing(c, docs)
    ctl = next(r for r in get(DEST / "controls.json") if r["id"] == k)
    assert hits == ctl["hits"] and materials(c, docs, question) == ctl["digest"]
    heads = {r["head"] for r in data("sessions") if r["id"] == k}
    assert len(heads) == 1
    return c, docs, question, dict(id=k, seal=ctl["digest"], hits=hits), heads.pop()


def writer(parent, row, arm):
    place = previous(parent / "ownership" / row["id"] / arm)
    assert place
    req = get(place / "request.json")
    assert req["arm"] == arm and req["start"] == row["start"] and req["id"] == row["id"]
    origin = integrity(place)["hashes"]["session.json"]
    return place, origin


def inventory(root):
    seq = order()
    keep = True
    for row in seq:
        k = row["id"]
        for arm in row["arms"]:
            record = previous(root / k / arm)
            if not record:
                keep = False
                continue
            assert keep, "A gap appeared inside the frozen prefix"
            yield row, arm, record


def collect(parent, again, *, close=CLOSE):
    root = parent / "continuity"
    root.mkdir(exist_ok=True)
    fingerprinted = fingerprint()
    for i, row in enumerate(order(), 1):
        k = row["id"]
        if datetime.now(timezone.utc) >= close:
            print("Stopping at protocol cutoff.")
            return
        if all(previous(root / k / a) for a in ARMS):
            continue
        c, docs, question, base, head = inputs(k)
        for arm in row["arms"]:
            if previous(root / k / arm):
                continue
            place, origin = writer(parent, row, arm)
            with setup(c, "archive", docs) as w:
                assert head == w.head
                stamp = restore(w, place)
                dest = allocate(root / k / arm, again)
                meta = dict(
                    **base,
                    arm=arm,
                    start=row["start"],
                    stage="continuity",
                    writer=origin,
                    store=stamp,
                    build=fingerprinted,
                )
                print("Pair", i, k, arm, flush=True)
                receipt(dest, "opus", 76, w, question, meta)


def verify(parent):
    seq = order(True)
    test = {}
    for row in seq:
        if row["start"] not in test:
            test[row["start"]] = row
    print("Order", len(seq), Counter(r["arms"][0] for r in seq))
    for start, row in test.items():
        k = row["id"]
        c, docs, _, _, head = inputs(k)
        orig = previous(parent / "handoff" / k / start)
        assert orig
        with setup(c, "archive", docs) as w:
            assert head == w.head
            stamp = restore(w, orig)
            assert stamp == submitted(orig / "carry" / "replica")
            expected = get(orig / "carry" / "status.json")

            def reasons(status):
                return Counter(r["reason"] for r in status["proposed"]["entries"])

            assert reasons(w.facts()) == reasons(expected)
        print("Verified transfer on H fixture", k, start, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["verify", "run", "grade"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--retry", action="store_true")
    args = p.parse_args()
    parent = args.root.resolve()
    if args.phase == "verify":
        verify(parent)
    elif args.phase == "run":
        collect(parent, args.retry)
    else:
        from .continuity_scores import grade_all

        grade_all(parent)
