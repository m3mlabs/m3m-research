"""Two readers of a real K file handoff, with or without its actual m3m replica."""

import argparse
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from random import Random

from .collect import allocate, completed, fingerprint, receipt, sha
from .continuity import inputs, restore, submitted, writer
from .effects import DEST, data, lines_of
from .handoff import previous
from .history import digest
from .merge_sources import extra, hash_text, safe
from .ownership import FRAME
from .score import get, lines
from .ticket_run import guard, ordered, separate
from .windows_close import below
from .workspace import setup, step
from .writer_signal import ticket_flags

ROLE = "responsible"
ARMS = ["files", "both"]
CLOSE = datetime(2026, 12, 24, 4, 50, tzinfo=timezone.utc)


def handoffs():
    docs = {r["key"]: r["reason"] for r in lines_of("filing-cards")}
    results = {}
    for r in lines_of("ownership-probes"):
        if r["arm"] != ROLE:
            continue
        k = r["id"]
        files = {}
        for f in extra(r):
            name = f["path"]
            assert safe(name) and f["state"] == "created" and name not in files
            content = docs[f["blob"]]
            assert (
                hash_text(content) == f["blob"] and ticket_flags(FRAME[k], content) == f["tickets"]
            )
            files[name] = content
        assert k not in results
        results[k] = dict(sorted(files.items()))
    assert results.keys() == FRAME.keys() and sum(map(bool, results.values())) == 49
    return results


def order(transfers):
    groups = defaultdict(list)
    for r in sorted(get(DEST / "ownership.json"), key=lambda r: r["id"]):
        k = r["id"]
        groups[(r["start"], bool(transfers[k]))].append(k)
    rng = Random(761980)
    keys = sorted(groups)
    for key in keys:
        rng.shuffle(groups[key])
    counts = Counter()
    items = []
    total = len(transfers)
    for i in range(1, total + 1):
        active = [p for p in keys if counts[p] < len(groups[p])]
        key = max(active, key=lambda p: i * len(groups[p]) - total * counts[p])
        items.append(dict(id=groups[key][counts[key]], start=key[0], position=i))
        counts[key] += 1
    assert len(items) == len({r["id"] for r in items}) == 64
    for r in items:
        arms = ARMS.copy()
        rng.shuffle(arms)
        yield dict(**r, arms=arms)


@contextmanager
def checkout(parent, row, files, arm):
    k = row["id"]
    assert arm in row["arms"]
    c, docs, q, ctl, head = inputs(k)
    place, origin = writer(parent, row, ROLE)
    assert get(place / "request.json")["stage"] == "ownership"
    with setup(c, "archive", docs) as w:
        assert w.head == head
        for name in files:
            path = w.repo / name
            assert safe(name) and path.resolve() == path and not path.exists()
        if files:
            step(w, "2026-12-02", files, "docs: merge release handoff")
            w.head = w.git("rev-parse", "HEAD").strip()
        assert (head != w.head) == bool(files)
        assert not w.git("status", "--porcelain")
        paths = {name: sha(w.repo / name) for name in files}
        assert paths == {name: hash_text(text) for name, text in files.items()}
        replica = submitted(place / "carry" / "replica")
        stamp = restore(w, place) if arm == "both" else ""
        assert not stamp or stamp == replica
        proof = dict(
            **ctl,
            base_head=head,
            head=w.head,
            prompt_hash=digest(q),
            extra=paths,
            writer=origin,
            replica=replica,
            combined=digest([ctl["seal"], paths, w.head]),
        )
        yield w, q, proof, stamp


def verify(parent):
    files = handoffs()
    authors = {r["id"]: r for r in data("ownership-writers") if r["arm"] == ROLE}
    proofs = []
    for row in order(files):
        k = row["id"]
        with checkout(parent, row, files[k], "both") as (w, _, proof, stamp):
            assert proof["writer"] == authors[k]["session_hash"] and stamp
            place, _ = writer(parent, row, ROLE)
            expected = get(place / "carry" / "status.json")

            def active(status):
                return Counter(r["reason"] for r in status["proposed"]["entries"])

            assert active(w.facts()) == active(expected)
        if row["position"] <= 4:
            with checkout(parent, row, files[k], "files") as (w, _, compare, control):
                assert compare == proof and not control and w.facts()["proposed"]["count"] == 4
        proofs.append(dict(**row, **{a: b for a, b in proof.items() if a != "id"}))
        print(row["position"], k, len(files[k]), flush=True)
    lines(DEST / "merge.jsonl", proofs)


def planned():
    files = handoffs()
    for row, record in zip(order(files), lines_of("merge"), strict=True):
        assert all(row[k] == record[k] for k in row)
        paths = {k: hash_text(s) for k, s in files[row["id"]].items()}
        assert paths == record["extra"]
        yield row, record, files[row["id"]]


def check_prior(parent):
    guard(parent)
    calls = [(row["id"], a) for row in ordered() for a in separate(row)]
    assert len(calls) == 337 and all(completed(parent / "tickets" / k / a) for k, a in calls)
    below(parent, "merge")


def collect(parent, retry):
    check_prior(parent)
    root = parent / "merge"
    root.mkdir(exist_ok=True)
    build = fingerprint()
    for row, record, files in planned():
        if datetime.now(timezone.utc) >= CLOSE:
            print("Reached the final start time for pairs.")
            return
        k = row["id"]
        for arm in row["arms"]:
            folder = root / k / arm
            if completed(folder):
                continue
            with checkout(parent, row, files, arm) as (w, q, proof, stamp):
                assert all(record[a] == v for a, v in proof.items())
                meta = dict(
                    proof,
                    stage="merge",
                    start=row["start"],
                    arm=arm,
                    store=stamp,
                    position=row["position"],
                    build=build,
                )
                del meta["head"]
                print(row["position"], k, arm, flush=True)
                receipt(allocate(folder, retry), "opus", 76, w, q, meta)


def inventory(parent):
    seen_gap = False
    for row, record, files in planned():
        for arm in row["arms"]:
            path = previous(parent / "merge" / row["id"] / arm)
            if not path:
                seen_gap = True
                continue
            assert not seen_gap
            yield record, files, arm, path


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase", choices=["verify", "run"])
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--retry", action="store_true")
    a = p.parse_args()
    if not __debug__:
        raise SystemExit("Integrity checks required")
    if a.phase == "verify":
        verify(a.root.resolve())
    else:
        collect(a.root.resolve(), a.retry)
