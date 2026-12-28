"""Which earlier work can a reader find from the issue and three code hits?"""

import argparse
import re
from collections import Counter, defaultdict

if __package__:
    from .inspection import CODING, LINKS, csv_text, report
    from .path_history import by_rank, union
    from .path_review import (
        LABELS,
        P,
        contingent,
        digest,
        emit,
        encode,
        key,
        labels,
        read,
        read_all,
    )
else:
    from inspection import CODING, LINKS, csv_text, report
    from path_history import by_rank, union
    from path_review import LABELS, P, contingent, digest, emit, encode, key, labels, read, read_all

LIST = "issue-screen.jsonl"
FOLDER = "request-ratings"
SELECTION = ("issue", "first", "matched")


def frame():
    methods = {v: {} for v in SELECTION}
    for r in read(P / "issue-pairs.csv"):
        if r["method"] in methods and int(r["either"]):
            assert r["lookup"] == "1"
            methods[r["method"]][key(r)] = r
    all_pairs = methods["issue"].keys()
    assert [len(methods[k]) for k in SELECTION] == [912, 425, 528]
    assert all(set(v) <= all_pairs for v in methods.values())
    old, groups = {}, defaultdict(list)
    for name in ("inspection-pairs", "content-review"):
        for r in read(P / (name + ".csv")):
            k = key(r)
            if k not in all_pairs or k in old:
                continue
            old[k] = dict(r, original=name)
            label = r["assessment"]
            groups["decision" if label in LABELS[:2] else label].append(k)
    assert Counter(v["original"] for v in old.values()) == {
        "inspection-pairs": 506,
        "content-review": 4,
    }
    repeat = set()
    for g in ("decision", "pointer", "unrelated"):
        repeat.update(sorted(groups[g], key=lambda k: digest("request-repeat", k))[:20])
    pending = sorted((all_pairs - old.keys()) | repeat, key=lambda k: digest("request-review", k))
    assert len(repeat) == 60 and len(pending) == 462
    return methods, old, repeat, pending


def design():
    methods, old, repeat, pending = frame()
    files = read(P / LIST)
    assert len(pending) == len(files)
    for j, (pair, meta) in enumerate(zip(pending, files), 1):
        assert key(meta) == pair and meta["number"] == j and meta["source"] == "trace"
        assert re.fullmatch("[0-9a-f]{64}", meta["sha256"])
        if pair in repeat and old[pair]["original"] == "content-review":
            assert meta["earlier_commit"] == old[pair]["earlier_commit"]
    return methods, old, repeat, files


def histories():
    authors, visits, pairs, calendar = read_all(read(P / "accumulation.jsonl"), True)
    current = {j["id"]: j for r in read(P / "issue-routes.jsonl") for j in r["readers"]}
    catalog = {
        i: {x.rsplit(":", 1)[0] for x in a["wider"]["registered"]} for i, a in authors.items()
    }
    logs = read(P / "issue-logs.jsonl")
    assert len(logs) == len(visits) == len(current) == 952
    seen = {}
    counts = Counter()
    for q in logs:
        k = q["id"]
        assert q["rev"] == current[k]["rev"] == calendar[k]["commit"] and k not in seen
        raw = q["logs"]
        windows = current[k]["windows"]
        assert len(windows) == len(raw) == 3
        paths = {w["cell"]["path"] for w in windows}
        assert len(paths) == 3
        for w, log in zip(windows, raw):
            assert log[:5] == w["log"] and len(log) == len(set(log))
            assert all(re.fullmatch("[0-9a-f]{40}", r) for r in log)
        prior = set(calendar[k]["prior"])
        commits = {authors[i]["commit"] for i in prior}
        idx = {i for i in prior if paths & catalog[i]}
        small = [[r for r in log if r in commits] for log in raw]
        seen[k] = by_rank(raw), by_rank(small), idx
        for depth in (5, 20, 100, None):
            counts[f"last{depth or 'all'}"] += len(union([h[:depth] for h in raw]))
        counts["filtered5"] += len(union([h[:5] for h in small]))
        counts["paths"] += len(idx)
    assert len(pairs) == 19398 and seen.keys() == visits.keys()
    positions = {}
    for r in pairs:
        k, slot = r["id"], r["slot"]
        large, small, idx = seen[k]
        rev = authors[slot]["commit"]
        rank = large.get(rev)
        count = small.get(rev)
        if rank is None:
            assert count is None
        else:
            assert 1 <= count <= rank
        positions[k, r["prior"]] = dict(depth=rank, filtered=count, on_path=int(slot in idx))
    return positions, counts


def screened():
    methods, base, repeat, files = design()
    citations = defaultdict(list)
    for line in read(P / "issue-screen-evidence.jsonl"):
        assert re.fullmatch("[a-f0-9]{64}", line["sha256"])
        citations[line["number"]].append(line["ref"])
    judgments = labels(FOLDER)
    assert len(citations) == len(judgments) == len(files)
    check = []
    for meta, entry in zip(files, judgments):
        assert entry[3].split() == citations[meta["number"]]
        k = key(meta)
        if k in repeat:
            check.append((base[k]["assessment"], entry[1]))
        else:
            assert k not in base
            base[k] = dict(meta, **dict(zip(CODING, entry[1:])), original="issue-screen")
    assert len(check) == 60 and base.keys() == methods["issue"].keys()
    pos, counts = histories()
    output = []
    for pair, r in sorted(methods["issue"].items()):
        h = base[pair]
        if r["label"] != "unknown":
            assert r["label"] == h["assessment"] and h["support"] == r["support"]
        vals = pos[pair]
        assert int(r["recent"]) == int(0 < (vals["depth"] or 0) <= 5)
        row = {name: h[name] for name in (*LINKS, *CODING, "original")}
        row.update(vals, previous=int(r["label"] != "unknown"))
        for scope, source in methods.items():
            x = source.get(pair)
            for field in ("read", "lookup", "history", "discussions"):
                row[scope + "_" + field] = int(x[field]) if x else 0
        output.append(row)
    return output, contingent(check), counts


def results(items):
    out = {}
    for scope in SELECTION:
        for tag, rule in [
            ("any", lambda r: True),
            ("beyond_text", lambda r: not r[scope + "_discussions"]),
            ("additional", lambda r: not r[scope + "_history"]),
        ]:
            group = [r for r in items if rule(r)]
            for path in ("read", "lookup"):
                out[scope + "/" + tag + "/" + path] = report(
                    [r for r in group if r[scope + "_" + path]]
                )
    for name, subset in [
        ("previous", lambda r: r["previous"]),
        ("outside", lambda r: not r["previous"]),
        ("fresh", lambda r: r["original"] == "issue-screen"),
        ("existing", lambda r: r["original"] != "issue-screen"),
    ]:
        selected = [r for r in items if subset(r)]
        out[name] = report(selected)
        out[name + "/extra"] = report([r for r in selected if not r["issue_history"]])
    projects = sorted({r["project"] for r in items})
    remainder = [r for r in items if not r["issue_history"]]
    prime = {}
    for project in projects:
        q = [r for r in remainder if r["project"] == project]
        prime[project] = report(q)
    for name, choose in [
        ("last20", lambda r: not r["depth"] or r["depth"] > 20),
        ("last100", lambda r: not r["depth"] or r["depth"] > 100),
        ("lastall", lambda r: not r["depth"]),
        ("filtered5", lambda r: not r["filtered"] or r["filtered"] > 5),
        ("paths", lambda r: not r["on_path"]),
    ]:
        out["missed/" + name] = report([r for r in remainder if choose(r)])
    return dict(counts=out, projects=prime)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--plan", action="store_true")
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    if args.plan:
        design()
        histories()
        print("Schedule, retained ratings and history prefixes checked")
    else:
        output, checks, work = screened()
        result = dict(**results(output), checks=checks, work=work)
        emit(P / "issue-census.csv", csv_text(output), args.write)
        emit(P / "issue-census.json", encode(result), args.write)
        print(checks, work)
        for k, r in result["counts"].items():
            print(k, r["n"], r["decisions"], r["with_any"])
