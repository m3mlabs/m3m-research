"""Recompute the reported primary contrasts independently with the Python standard library.

Run as 'python3 review/verify.py' from the extracted evidence directory.
This verifier never invokes an agent, a test program or a network service.
"""

import argparse
import collections
import csv
import functools
import hashlib
import json
import math
import statistics
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
PAPER = BASE / "paper"


def rows(key):
    with (PAPER / (key + ".csv")).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load(key):
    return json.loads((PAPER / (key + ".json")).read_text(encoding="utf-8"))


def records(key):
    return [
        json.loads(s)
        for s in (PAPER / (key + ".jsonl")).read_text(encoding="utf-8").splitlines()
        if s.strip()
    ]


def manifest():
    f = BASE / "SHA256SUMS"
    if not f.exists():
        print("Source tree without a package inventory")
        return
    paths = set()
    for line in f.read_text().splitlines():
        value, relative = line.split("  ", 1)
        p = (BASE / relative).resolve()
        assert p.is_relative_to(BASE) and p.is_file() and relative not in paths
        assert hashlib.sha256(p.read_bytes()).hexdigest() == value, relative
        paths.add(relative)
    print("SHA-256 verified for", len(paths), "packaged files")


@functools.lru_cache(None)
def cutoff(n, alpha):
    """Independent t quantile using integer powers of the cosine integral."""
    df = n - 1
    assert df >= 1 and 0 < alpha < 1

    def area(theta):
        co = math.cos(theta)
        si = math.sin(theta)
        exponent = df - 1
        val = theta if exponent % 2 == 0 else si
        for m in range(2 + exponent % 2, exponent + 1, 2):
            val = (si * co ** (m - 1) + (m - 1) * val) / m
        return val

    low = 0
    high = math.pi / 2
    goal = (1 - alpha) * area(high)
    for _ in range(70):
        mid = (low + high) / 2
        if area(mid) < goal:
            low = mid
        else:
            high = mid
    return math.tan(mid) * math.sqrt(df)


def flip(ds):
    """Group sign choices by absolute size and convolve binomial counts."""
    masses = collections.Counter(round(abs(d) * 12) for d in ds if d)
    assert all(abs(d * 12 - round(d * 12)) < 1e-7 for d in ds)
    counts = {0: 1}
    for size, n in masses.items():
        new = collections.Counter()
        for value, count in counts.items():
            for j in range(n + 1):
                new[value + size * (n - 2 * j)] += math.comb(n, j) * count
        counts = new
    goal = round(abs(sum(ds)) * 12)
    return sum(count for k, count in counts.items() if abs(k) >= goal) / sum(counts.values())


def infer(ds, alpha):
    n = len(ds)
    avg = statistics.fmean(ds)
    sd = statistics.stdev(ds)
    if sd:
        shift = cutoff(n, alpha) * sd / math.sqrt(n)
        low, high = avg - shift, avg + shift
    else:
        mass = 1 - (alpha / 2) ** (1 / n)
        low = avg - (avg + 1) * mass
        high = avg + (1 - avg) * mass
    return dict(
        n=n,
        alpha=alpha,
        mean=avg,
        lower=low,
        upper=high,
        gained=sum(d > 0 for d in ds),
        lost=sum(d < 0 for d in ds),
        tied=ds.count(0),
        sign_flip=flip(ds),
    )


def report(name, ds, alpha, expect=None):
    fresh = infer(ds, alpha)
    if expect is not None:
        for k, v in fresh.items():
            assert abs(v - expect[k]) < 1e-8, (name, k, v, expect[k])
    print(
        f"{name:<30s} {len(ds):>4d}  {100 * fresh['mean']:+7.2f}  "
        f"{100 * fresh['lower']:7.2f}  {100 * fresh['upper']:7.2f}  "
        f"{fresh['gained']:4d}  {fresh['lost']:4d}  {fresh['tied']:4d}"
    )
    return fresh


def recompute_answer(specs, inputs, outputs):
    assert len(inputs) == len(outputs) and inputs
    keys = {s["key"] for s in specs}
    valid = all(o.get("exact") and set(o["wire"]) == keys and not o["mutation"] for o in outputs)
    matches = {}
    for s in specs:
        possibilities = {"0", "1"}
        for row, observation in zip(inputs, outputs):
            i = s["inputs"].index(row[s["source"]])
            actual = observation.get("wire", {}).get(s["key"]) if observation.get("exact") else None
            for bit in range(2):
                value = s["results"][bit][i]
                if type(value) is not type(actual) or value != actual:
                    possibilities.discard(str(bit))
        assert len(possibilities) <= 1
        matches[s["key"]] = next(iter(possibilities), "")
    return int(valid), matches


def regrade(prefix, planned, fields, sessions):
    truth = load("behavior-key")
    seen = set()
    for observed in records(prefix + "observations"):
        key = observed["id"], observed["arm"]
        assert key not in seen and key in sessions
        seen.add(key)
        case = planned[key[0]]
        specs = truth["fields"][case["domain"]]
        ok, matches = recompute_answer(
            specs, truth["records"][case["id"]], observed["observations"]
        )
        assert int(sessions[key]["form"]) == ok
        assert matches == {r["name"]: r["observed"] for r in fields[key]}
        assert all(specs[int(r["order"])]["key"] == r["name"] for r in fields[key])
    assert seen == sessions.keys()
    if prefix != "handoff-":
        return
    for version in ("handoff-", "additional-"):
        if not (PAPER / (version + "writers.csv")).exists():
            assert version == "additional-"
            continue
        writers = {(r["id"], r["start"]): r for r in rows(version + "writers")}
        for record in records(version + "intake"):
            w = writers.pop((record["id"], record["start"]))
            domain = planned[record["id"]]["domain"]
            samples = truth["validators"][domain]
            errors = 0
            assert len(samples) == len(record["observations"])
            for (kind, row, target), reply in zip(samples, record["observations"]):
                assert target is (kind == "valid")
                if reply.get("observed") is not target or reply.get("mutation", True):
                    errors += 1
            assert int(w["n_checks"]) == len(samples)
            assert int(w["failed_checks"]) == errors and int(w["pass_intake"]) == int(errors == 0)
        assert not writers


def native(panel):
    prefix = "" if panel == "contracts" else panel + "-"
    sessions = {(r["id"], r["arm"]): r for r in rows(prefix + "sessions")}
    planned = {r["id"]: r for r in load("schedule")["assignments"]}
    assert len(planned) == 192
    fields = collections.defaultdict(list)
    for d in rows(prefix + "decisions"):
        r = planned[d["id"]]
        pos = int(d["order"])
        revised = int(pos in r["changed"])
        assert revised == int(d["revised"])
        assert r["bits"][pos] == int(d["latest"])
        assert (int(d["latest"]) ^ revised) == int(d["old"])
        assert int(d["expired"]) == int(r["lapse"] and r["levels"][pos] == "handover")
        assert int(d["correct"]) == int(d["observed"] == d["latest"])
        fields[d["id"], d["arm"]].append(d)
    assert fields.keys() == sessions.keys()
    regrade(prefix, planned, fields, sessions)
    for k, rs in fields.items():
        assert sorted(int(r["order"]) for r in rs) == list(range(6))
        assert sum(int(r["correct"]) for r in rs) == int(sessions[k]["correct"])
        assert int(sessions[k]["resolved"]) == int(
            all(int(r["correct"]) for r in rs) and int(sessions[k]["form"])
        )
    specs = {
        "contracts": [
            ("A1", "current", "archive", "all", 128),
            ("A2", "current", "archive", "expired", 64),
            ("B", "current", "old", "revised", 96),
        ],
        "handoff": [
            ("H1", "capture_carry", "capture_bypass", "expired", 64),
            ("H2", "upkeep_carry", "upkeep_bypass", "revised", 64),
        ],
        "joined": [("S", "current", "joined", "all", 64)],
        "inline": [("C", "linked", "inline", "expired", 64)],
    }
    alpha = 0.05 / len(specs[panel])
    claims = load(panel + "-results")
    equal = set()
    if panel == "handoff":
        equal = {(u["id"], u["start"]) for u in rows("handoff-writers") if int(u["identical"])}
    all_keys = set()
    for q, t, c, m, n in specs[panel]:
        pool = []
        for k, r in planned.items():
            if {
                "A1": not r["lapse"],
                "A2": r["lapse"],
                "B": "old" in r["arms"],
                "H1": r["lapse"],
                "H2": r["lapse"],
                "S": not r["lapse"] and r["model"] == "opus",
                "C": r["lapse"],
            }[q]:
                pool.append(k)
        assert len(pool) == n

        def score(k, arm):
            all_keys.add((k, arm))
            selected = [int(r["correct"]) for r in fields[k, arm] if m == "all" or r[m] == "1"]
            assert len(selected) == {"all": 6, "revised": 3, "expired": 2}[m]
            return sum(selected) / len(selected)

        ds = []
        for k in pool:
            if (k, t.split("_")[0]) in equal:
                assert (k, t) not in fields and (k, c) not in fields
                ds.append(0)
            else:
                assert sessions[k, t]["model"] == sessions[k, c]["model"]
                ds.append(score(k, t) - score(k, c))
        target = claims["scores"][m] if q == "C" else claims["comparisons"][q]["primary"]
        report(q + " / " + m, ds, alpha, target)
    assert all_keys == sessions.keys()


def public(panel):
    expected = {"local": 167, "strong": 167, "direct": 167, "field": 59, "triage": 114}
    trials = rows(panel + "-repairs")
    n = expected[panel]
    sets = 2 if panel == "local" else 1
    arms = ["inherited", "reset"] if panel == "field" else ["summary", "archive", "source"]
    jobs = {r["id"] for r in trials}
    assert len(jobs) == n and len(trials) == len(arms) * sets * n
    if panel in ("local", "direct", "strong"):
        codes = {row["id"]: row for row in rows("note-review")}
        handoffs = records("handoff-text")
        assert len(handoffs) == n and jobs == set(codes) == {x["id"] for x in handoffs}
        for x in handoffs:
            audit = codes[x["id"]]
            assert (not x["text"]) == (audit["support"] == "empty")
            assert audit["origin"] == x["origin"]
            assert (
                audit["note_sha"] == x["note_sha"] == hashlib.sha256(x["text"].encode()).hexdigest()
            )
    by = {(r["id"], r["arm"], int(r["copy"])): r for r in trials}
    assert len(by) == len(trials)
    for record in trials:
        if record["reuse"]:
            src = by[record["id"], record["reuse"], int(record["copy"])]
            for k in ("patch", "resolved", "double"):
                assert src[k] == record[k]
    result = load(panel + "-results")
    for a, b in (
        [("inherited", "reset")]
        if panel == "field"
        else [("summary", "archive"), ("summary", "source"), ("source", "archive")]
    ):
        prob = 0.025 if a == "summary" else 0.05
        ds = [
            statistics.fmean(
                int(by[k, a, i]["resolved"]) - int(by[k, b, i]["resolved"]) for i in range(sets)
            )
            for k in sorted(jobs)
        ]
        target = (
            result["comparisons"][a + "_minus_" + b]["main"]
            if panel == "triage"
            else result["questions"][a + "_vs_" + b]["resolved"]
        )
        report(panel + " / " + a + "-" + b, ds, prob, target)


def omissions():
    inventory = rows("omissions")
    jobs = collections.defaultdict(dict)
    for x in inventory:
        assert x["first"] == x["second"] and x["calibrated"] == "1"
        assert x["role"] not in jobs[x["id"]]
        jobs[x["id"]][x["role"]] = x
    assert len(inventory) == 156
    assert set(jobs) == {r["id"] for r in rows("windows") if int(r["directly_modified"])}
    sections = collections.Counter()
    for k, v in jobs.items():
        assert v["accepted"]["result"] == "passes"
        a = v["linked"]
        j = int(a["link_line"]) - int(a["old_offset"])
        assert 0 < j <= int(a["remove"]) and a["path"] == a["link_path"]
        if int(a["blocks"]) == 1:
            assert "other" not in v and a["result"] == "new"
            continue
        for role in ("linked", "other"):
            sections[role, v[role]["result"]] += 1
    assert len(jobs) == 60 and sum(sections.values()) == 72
    print("Repair omissions", dict(sections))
    fib = records("fibonacci")
    assert len(fib) == 16
    assert len({(r["keep_expression"], r["rewrite"], r["trial"], r["trace"]) for r in fib}) == 16
    for x in fib:
        current = x["keep_expression"]
        if not current:
            assert x["result"] == "1"
        elif not x["rewrite"]:
            assert x["result"].startswith("Limit(")
        else:
            assert x["result"] == "GoldenRatio"
        if x["trace"]:
            assert x["calls"][1][0] == "fibonacci(1 + 1/n)"
            assert x["calls"][1][2] == ("fibonacci(1 + 1/n)" if current else "fibonacci(1/n)")
    print("Four Fibonacci code combinations, plain and traced, verified twice")


def history():
    omissions()
    search = records("search")
    assert len(search) == 2168
    focused = [x for x in search if x["n"] >= 20 and x["lines"]["eligible"]]
    assert len(focused) == 187

    def found(x, k):
        return int((x["lines"][k] or 999999) <= 5)

    report("R / combined-BM25", [found(x, "combined") - found(x, "bm25") for x in focused], 0.05)
    paths = rows("hook-data")
    assert len(paths) == 256
    report("R / eight-one", [int(r["wider_read"]) - int(r["first_read"]) for r in paths], 0.05)
    for name in ("survival", "python-survival"):
        later = [r for r in rows(name) if r["point"] == "later"]
        assert len(later) == 159
        print(
            name,
            "later",
            len(later),
            "evaluable",
            sum(int(r["eligible"]) for r in later),
            "protected",
            sum(int(r["protected"] or 0) for r in later),
        )
    views = records("joined")
    assert len(views) == 1152
    assert sum(r["correct"] for r in views) == sum(r["available"] for r in views) == 1024
    assert not any(r["wrong"] for r in views)


def main():
    if not __debug__:
        raise RuntimeError("Run without Python optimization")
    p = argparse.ArgumentParser()
    p.add_argument(
        "--only",
        nargs="+",
        choices=[
            "history",
            "contracts",
            "joined",
            "handoff",
            "inline",
            "local",
            "strong",
            "direct",
            "triage",
            "field",
        ],
    )
    a = p.parse_args()
    manifest()
    print("Comparison                         n    Points    Lower    Upper   Win  Loss   Tie")
    for k in a.only or [
        "contracts",
        "handoff",
        "joined",
        "inline",
        "local",
        "direct",
        "strong",
        "triage",
        "field",
        "history",
    ]:
        if k == "history":
            history()
        elif k in ("contracts", "handoff", "joined", "inline"):
            native(k)
        else:
            public(k)
    print("Checked all selected panels")


if __name__ == "__main__":
    main()
