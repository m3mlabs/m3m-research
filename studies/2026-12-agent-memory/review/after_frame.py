"""Check the population, earlier choices, file maps and executions on later work."""

import csv
import datetime
import re
from collections import Counter, defaultdict

from decisions import calibration, constant, digest
from verify import BASE, records, rows

SHA = re.compile("[0-9a-f]{64}")
PANELS = ("field", "local", "strong", "direct", "triage")
EMPTY = digest("{}")
OBSERVED = set(
    "pass fail IndentationError SyntaxError AttributeError TypeError KeyError AssertionError "
    "ValueError ImportError NameError RuntimeError other timeout unavailable unsafe".split()
)


def index(entries, key):
    out = {key(r): r for r in entries}
    assert len(out) == len(entries)
    return out


def as_seconds(dt):
    return int(datetime.datetime.fromisoformat(dt).timestamp())


def schedule(programs, controls):
    frame = index(records("after-frame"), lambda r: r["id"])
    sources = index(rows("public-sources"), lambda r: r["id"])
    assert frame.keys() == sources.keys() and len(frame) == 167
    with (BASE / "results/replay.csv").open(encoding="utf-8", newline="") as f:
        replay = {r["id"]: r for r in csv.DictReader(f)}
    assert {r["id"] for r in rows("public-controls") if r["status"] == "reproduced"} == frame.keys()
    earlier = {}
    for k, r in frame.items():
        t = replay[k]
        assert r["repo"] == t["project"] and r["base"] == t["opening_base"]
        assert t["landing"] == r["landing"] and t["twice"] == "1"
        assert r["created"] == as_seconds(t["opened"])
        assert r["available"] == as_seconds(t["integrated"])
        assert r["files"] == sorted(set(r["files"])) and r["files"]
        assert all(p.endswith(".py") for p in r["files"])
        assert r["test"] == sources[k]["tests_sha"] and SHA.fullmatch(r["forward"])
        if "number" in r:
            n = r["number"]
            assert n not in earlier and controls[n, "accepted"]["id"] == k
            assert r["probe"] == digest(programs[n])
            earlier[n] = r
    assert earlier.keys() == programs.keys()
    links = {}
    for n, old in earlier.items():
        for k, r in frame.items():
            if old["repo"] != r["repo"] or old["id"] == k:
                continue
            commits = r["start"] - old["end"]
            age = r["created"] - old["available"]
            if commits >= 0 and age > 0:
                links[n, k] = dict(
                    earlier=old["id"],
                    id=k,
                    number=n,
                    repo=r["repo"],
                    base=r["base"],
                    probe=old["probe"],
                    seconds=age,
                    intervening=commits,
                    shared=sorted(set(r["files"]) & set(old["files"])),
                )
    assert len(links) == 440 and list(links.values()) == records("after-links")
    assert {n for n, _ in links} == earlier.keys()
    assert sum(bool(v["shared"]) for v in links.values()) == 24
    return frame, earlier, links


def inputs(jobs, controls):
    raw = records("after-inputs")
    assigned = index(raw, lambda r: (r["panel"], r["id"], r["copy"], r["arm"]))
    reference = {k: assigned["reference", k, 0, "accepted"]["variant"] for k in jobs}
    assert len(jobs) == 121 and all(SHA.fullmatch(v) for v in reference.values())
    for (n, tree), r in controls.items():
        if tree == "accepted" and n != 38 and r["id"] in jobs:
            assert r["variant"] == reference[r["id"]]
    expected = [
        dict(id=k, panel="reference", arm="accepted", copy=0, patch="", grade=1, variant=v)
        for k, v in sorted(reference.items())
    ]
    signatures = {}
    for panel in PANELS:
        for r in rows(panel + "-repairs"):
            k = r["id"]
            if k not in jobs:
                continue
            entry = assigned[panel, k, int(r["copy"]), r["arm"]]
            v, patch = entry["variant"], r["patch"]
            assert bool(v) == bool(patch)
            if patch:
                assert SHA.fullmatch(v)
                assert signatures.setdefault((k, patch), v) == v
                if panel == "field":
                    assert v == patch
            else:
                assert r["resolved"] == "0"
            expected.append(
                dict(
                    id=k,
                    panel=panel,
                    copy=int(r["copy"]),
                    arm=r["arm"],
                    grade=int(r["resolved"]),
                    patch=patch,
                    variant=v,
                )
            )
    assert len(raw) == 1919 and raw == expected
    for r in rows("choices-study"):
        if r["patch"] and r["id"] in jobs and r["probe"]:
            assert signatures[r["id"], r["patch"]] == r["variant"]
    edits = index(records("after-edits"), lambda r: (r["id"], r["variant"]))
    assert edits.keys() == {(r["id"], r["variant"]) for r in raw if r["variant"]}
    watches, variants = defaultdict(set), defaultdict(set)
    for (k, v), r in edits.items():
        watches[k].update(r["spans"])
        variants[k].add(v)
        for spans in r["spans"].values():
            assert all(1 <= a <= b for a, b in spans)
    assert watches.keys() == variants.keys() == jobs and len(edits) == 797
    return reference, edits, raw, {k: sorted(s) for k, s in watches.items()}, variants


def observation(src):
    begin, mark, end = src.rpartition("\ntry:\n")
    original = '    result = "pass" if trial() else "fail"'
    assert mark and end.count(original) == 1
    changed = end.replace(original, "    sys.settrace(observe)\n" + original)
    return digest(
        begin
        + constant("after_execute.py", "TRACE")
        + mark
        + changed
        + constant("after_execute.py", "EMIT")
    )


def grade(r):
    assert SHA.fullmatch(r["raw_hash"]) and r["total"] >= 0
    assert r["resolved"] == (r["status"] == "reproduced")
    if r["error"]:
        assert r["status"] == "runtime" and not r["resolved"]
        return
    assert 0 <= r["flipped"] <= r["required"] and r["required"] > 0
    if r["missing"]:
        assert r["status"] == "missing_selector"
    elif r["flipped"] < r["required"]:
        assert r["status"] == "no_exact_flip"
    elif r["lost"]:
        assert r["status"] == "regression_or_other_failure"
    else:
        assert r["status"] in {"reproduced", "regression_or_other_failure"}


def status(r):
    values = {q["status"] for q in r["runs"]}
    return next(iter(values)) if len(values) == 1 else "disagree"


def read():
    _, controls, programs = calibration()
    frame, earlier, links = schedule(programs, controls)
    ref, edits, assigned, watches, variants = inputs({k for n, k in links}, controls)
    observers = {n: observation(s) for n, s in programs.items()}
    raw = {}
    for file, modes in [
        ("history", {"landing", "before", "solution", "observer"}),
        ("variants", {"candidate"}),
        ("reverse", {"undo", "later"}),
    ]:
        for r in records("after-" + file):
            mode, n, k, v = (r[f] for f in ("mode", "number", "id", "variant"))
            assert mode in modes and (mode, n, k, v) not in raw
            raw[mode, n, k, v] = r
    done = {}

    def take(mode, n, k, v):
        r = raw.pop((mode, n, k, v))
        watch = watches[k] if mode == "observer" else []
        expected = dict(
            mode=mode,
            number=n,
            id=k,
            variant=v,
            probe=earlier[n]["probe"],
            watch=watch,
            observer=observers[n] if watch else "",
            rev=frame[k]["landing" if mode == "landing" else "base"],
            reversal=earlier[n]["forward"] if mode in {"undo", "later"} else "",
        )
        assert r == dict(**expected, runs=r["runs"])
        assert len(r["runs"]) == (1 if watch else 2)
        for q in r["runs"]:
            if mode == "later":
                grade(q)
            elif q["status"] == "patch_conflict":
                assert mode == "undo" and status(r) == "patch_conflict"
            else:
                assert q["status"] in OBSERVED
                if watch and q["status"] not in ("unsafe", "timeout", "unavailable"):
                    assert set(q["trace"]) == {"module", "call"}
                    for group in q["trace"].values():
                        for p, linenos in group.items():
                            assert (
                                p in watch and linenos == sorted(set(linenos)) and min(linenos) > 0
                            )
                else:
                    assert set(q) == {"status"}
        done[mode, n, k, v] = r
        return status(r)

    for n, item in earlier.items():
        take("landing", n, item["id"], EMPTY)
    for n, k in links:
        before = take("before", n, k, EMPTY)
        solution = take("solution", n, k, ref[k])
        take("observer", n, k, EMPTY)
        for v in sorted(variants[k] - {ref[k]}):
            take("candidate", n, k, v)
        if before == solution == "pass":
            loss = take("undo", n, k, ref[k])
            if loss not in ("pass", "patch_conflict"):
                take("later", n, k, ref[k])
    assert not raw
    assert Counter(key[0] for key in done)["candidate"] == 2422
    return earlier, links, ref, edits, assigned, done


if __name__ == "__main__":
    _, controls, programs = calibration()
    _, old, links = schedule(programs, controls)
    ref, edits, answers, watch, variants = inputs({k for n, k in links}, controls)
    print(len(old), "sources", len(links), "pairs", len(ref), "jobs", len(edits), "variants")
