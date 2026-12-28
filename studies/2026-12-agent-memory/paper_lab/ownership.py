"""Controlled test of responsibility and explicit tool instructions. See ownership.md."""

import argparse
import json
import os
import shutil
from collections import Counter
from pathlib import Path
from random import Random

from .collect import allocate, fingerprint, receipt, sha, write
from .design import plan
from .effects import DEST
from .handoff import adopt, early, export, incoming, previous
from .history import SCHEMA, TARGET, archive, digest, reasons
from .observe import normalized
from .routes import hook
from .score import get, lines, stable, table
from .workscore import card, grade_writer
from .workspace import lookup, setup
from .writer_signal import exposure, ticket_flags

FRAME = {c["id"]: c for c in plan() if c["lapse"]}
ARMS = ["routine", "responsible", "named"]
DUTY = (
    "You're also responsible for handing off any release decisions that could be lost or "
    "contradicted later. The next shift works on a separate branch and won't see this conversation."
)
TOOL = "Use m3m for that handoff."
SCHEDULE = DEST / "ownership.json"


def schedule():
    rng = Random(339751)
    keys = {}
    for domain in sorted({c["domain"] for c in FRAME.values()}):
        samples = sorted(k for k, c in FRAME.items() if c["domain"] == domain)
        assert len(samples) == 8
        rng.shuffle(samples)
        batch = [(k, "capture" if j < 4 else "upkeep") for j, k in enumerate(samples)]
        rng.shuffle(batch)
        keys[domain] = batch
    out = []
    for num in range(8):
        jobs = [values[num] for values in keys.values()]
        rng.shuffle(jobs)
        for key, start in jobs:
            arms = ARMS.copy()
            rng.shuffle(arms)
            out.append(dict(id=key, start=start, arms=arms, round=num + 1))
    assert len(out) == len({x["id"] for x in out}) == 64
    return out


def prompt(c, mode):
    base = incoming(c)
    assert mode in ARMS
    if mode == "routine":
        return base
    text = DUTY + (" " + TOOL if mode == "named" else "")
    part = "\n\nFrom the release call"
    assert base.count(part) == 1
    return base.replace(part, " " + text + part)


def files(root):
    result = {}
    for place, dirs, paths in os.walk(root, followlinks=False):
        dirs[:] = [
            d
            for d in dirs
            if d
            not in {
                ".git",
                ".agents",
                ".claude",
                "__pycache__",
                ".pytest_cache",
                ".mypy_cache",
                ".ruff_cache",
            }
        ]
        for name in paths:
            p = Path(place) / name
            if p.is_symlink() or not p.is_file() or p.stat().st_size > 500_000:
                raise ValueError("unexpected file in writer checkout")
            result[p.relative_to(root).as_posix()] = sha(p)
    return result


def changes(c, before, root):
    after = files(root)
    out = []
    for key in sorted(set(before) | set(after)):
        if before.get(key) == after.get(key):
            continue
        state = "created" if key not in before else "removed" if key not in after else "modified"
        body = (root / key).read_text(errors="replace") if key in after else ""
        out.append(dict(path=key, state=state, tickets=ticket_flags(c, body), blob=after.get(key)))
    return out


def run_one(root, row, arm, limit, retry, build):
    k, start = row["id"], row["start"]
    c = FRAME[k]
    home = root / k / arm
    question = prompt(c, arm)
    done = previous(home)
    if done:
        assert get(done / "request.json")["prompt"] == question
        assert (done / "changes.json").exists()
        return
    dest = allocate(home, retry)
    with early(c, start, archive(c)) as w:
        baseline = files(w.repo)
        for pair in (root / k).glob("*/try*/request.json"):
            assert get(pair)["head"] == w.head
            assert get(pair)["snapshot"] == digest(baseline)
        export(w, w.root / "before")
        details = dict(
            id=k, start=start, stage="ownership", arm=arm, build=build, snapshot=digest(baseline)
        )
        try:
            receipt(dest, "opus", limit, w, question, details)
        finally:
            if dest.is_dir():
                shutil.move(w.root / "before", dest / "bypass")
                export(w, dest / "carry")
                write(dest / "changes.json", changes(c, baseline, w.repo))


def probe(w, notes, session):
    """Clean December state. Both probes use the same two complete files."""
    active = [m for m in notes if m["action"] != "removed"]

    def keys(text):
        text = normalized(text)
        return sorted(m["key"] for m in active if normalized(m["reason"]) in text)

    evidence = {}
    for label, name in (("schema", SCHEMA), ("exporter", TARGET)):
        detail = {}
        status = hook(
            w.repo,
            w.env,
            session + label,
            "cat " + name,
            (w.repo / name).read_text(),
            detail=detail,
        )
        assert not any(status["rc"])
        body = w.m3m("lookup", name, "--json")
        returned = [r["reason"] for s in json.loads(body)["sites"] for r in s["raises"]]
        found = sorted(
            m["key"]
            for m in active
            if any(normalized(m["reason"]) == normalized(text) for text in returned)
        )
        evidence[label] = dict(
            hook=keys(detail["read"]),
            lookup=found,
            hook_hash=digest(detail["read"]),
            lookup_hash=digest(sorted(returned)),
        )
    return evidence


def assess(root, complete):
    writers, scans, records, tests, cards = [], [], [], [], {}
    for row in schedule():
        key, start = row["id"], row["start"]
        c = FRAME[key]
        for order, arm in enumerate(row["arms"]):
            dest = previous(root / key / arm)
            if not dest:
                if complete:
                    raise ValueError("Study incomplete")
                continue
            req = get(dest / "request.json")
            assert req["model"] == "opus" and req["arm"] == arm
            meta, diff, check = grade_writer(c, start, dest, expected=prompt(c, arm))
            ident = dict(id=key, start=start, arm=arm)
            signals = exposure(c, dest)
            assert signals["current_prompt"] == 6
            writers.append(dict(**meta, arm=arm, order=order, **signals))
            tests.append(dict(**ident, observations=check["observations"]))
            change = get(dest / "changes.json")
            with setup(c, "archive", archive(c)) as w:
                adopt(w, dest / "carry")
                evidence = probe(w, diff, key + "k" + arm)
            scans.append(dict(**ident, probes=evidence, files=change))
            records.append(dict(**ident, claims=diff))
            for m in diff:
                if m["action"] != "removed" and m["seed"] is None:
                    k = m["key"]
                    item = card(c, m)
                    if k in cards:
                        assert cards[k] == item
                    cards[k] = item
    assert writers
    table(DEST / "ownership-writers.csv", writers)
    lines(DEST / "ownership-probes.jsonl", scans)
    lines(DEST / "ownership-claims.jsonl", records)
    lines(DEST / "ownership-intake.jsonl", tests)
    lines(DEST / "ownership-cards.jsonl", (cards[k] for k in sorted(cards)))
    print("Coded exposures from", len(writers), "writers. New records to assess:", len(cards))


def verify():
    import tempfile

    s = schedule()
    assert all(
        Counter(row["start"] for row in s if FRAME[row["id"]]["domain"] == domain)
        == {"capture": 4, "upkeep": 4}
        for domain in {c["domain"] for c in FRAME.values()}
    )
    for row in s:
        c = FRAME[row["id"]]
        assert prompt(c, "routine") == incoming(c)
        assert prompt(c, "named").replace(" " + TOOL, "") == prompt(c, "responsible")
        assert prompt(c, "responsible").replace(" " + DUTY, "") == incoming(c)
    c = FRAME[s[0]["id"]]
    names = [str(i) for i in range(6)]
    with tempfile.TemporaryDirectory(prefix="assignment-") as folder:
        with early(c, "upkeep", archive(c)) as w:
            orig = files(w.repo)
            (w.repo / "handoff.md").write_text(incoming(c))
            assert len(changes(c, orig, w.repo)) == 1
            assert changes(c, orig, w.repo)[0]["tickets"] == "111111"
            export(w, Path(folder) / "store")
        with setup(c, "archive", archive(c)) as w:
            adopt(w, Path(folder) / "store")
            notes = [
                dict(action="retained", key=n, reason=r)
                for n, r in zip(names, reasons(c, 0), strict=True)
            ]
            assert len(lookup(w)) == 6
            output = probe(w, notes, "benchmark")
            assert output["schema"]["lookup"] == names
            assert output["schema"]["hook"] == names
            assert not output["exporter"]["lookup"]
    stable(SCHEDULE, json.dumps(s, separators=(",", ":")) + "\n")
    print("Checked order, prompt isolation, anonymous file inventory and restored July coverage")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["verify", "run", "grade"])
    p.add_argument("--out", type=Path)
    p.add_argument("--limit", type=int, choices=range(1, 91), default=80, metavar="PCT")
    p.add_argument("--retry", action="store_true")
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    if args.mode == "verify":
        return verify()
    root = args.out.resolve()
    root.mkdir(parents=True, exist_ok=True)
    assert schedule() == get(SCHEDULE)
    if args.mode == "grade":
        return assess(root, not args.partial)
    build = fingerprint()
    for row in schedule():
        for arm in row["arms"]:
            run_one(root, row, arm, args.limit, args.retry, build)


if __name__ == "__main__":
    main()
