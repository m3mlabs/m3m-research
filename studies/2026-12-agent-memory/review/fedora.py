"""Reconstruct the periods controlled by each recognized call and its helper."""

import argparse
import re
from collections import Counter
from datetime import datetime, timezone

if __package__:
    from .citation_frame import histories, sha
    from .file_calendar import decode
    from .portfolios import P, emit, encode, read
    from .prediction import csv_text
else:
    from citation_frame import histories, sha
    from file_calendar import decode
    from portfolios import P, emit, encode, read
    from prediction import csv_text

PROJECT = "systemd/mkosi"
NAMES = ("mkosi/distributions/fedora.py", "mkosi/distribution/fedora.py", "mkosi/installer/dnf.py")
START = 1134
CHANGES = (1246, 1262, 1696, 1724, 1766)
FIRST = "05dedce7434c6b6f05223f7ec111a74f159829de"
BRANCH = {
    1246: "3d196cded43f0913132d93cfee4bb21cf888c112",
    1696: "c1bef56eafb6809a91816c3c17e57050c1724fc4",
    1766: "fd2145d647364606a3effd78bffc60f21602a7c3",
}


def source():
    events = next(h["events"] for h in histories() if h["project"] == PROJECT)
    index = next(
        d
        for k in range(1, 7)
        for d in read(P / f"other-files-{k}.jsonl")
        if d["project"] == PROJECT
    )
    assert len(events) == len(index["changes"]) == 3378 and events[START][0] == FIRST
    assert events[-1][0] == index["tip"]
    ids = [index["paths"].index(sha(s)) for s in NAMES]
    state = [0] * len(ids)
    positions = {}
    for i, changes in enumerate(index["changes"]):
        touched = []
        for op in changes:
            path, a, b = decode(op)
            if path in ids:
                k = ids.index(path)
                assert state[k] == a and b in (0, 1, 2)
                state[k] = b
                touched.append(k)
        if touched or i == START:
            positions[i] = dict(
                indices=[k for k, v in enumerate(state) if v], changed=sorted(touched)
            )
    return events, positions


def request(expr, default, release):
    if expr == "direct":
        return not (release >= 38)
    if expr == "minimum":
        return release >= 38
    if expr == "maximum":
        return release <= 37
    if expr == "omitted":
        assert type(default) is bool
        return default
    assert expr in ("explicit_true", "explicit_false")
    return expr == "explicit_true"


def digest(x):
    assert re.fullmatch("[a-f0-9]{64}", x)


def compare(history, events, positions):
    assert [r["pos"] for r in history] == [i for i in positions if i >= START]
    prior = {}
    last = None
    versions = 0
    for row in history:
        i = row["pos"]
        plan = positions[i]
        assert row["rev"] == events[i][0]
        files = {k: (n, h) for k, n, h in row["files"]}
        assert list(files) == plan["indices"]
        for k, (n, h) in files.items():
            digest(h)
            if k not in plan["changed"] and k in prior:
                assert (n, h) == prior[k]
            else:
                versions += 1
        caller = 0 if 0 in files else 1
        callee = 2 if 2 in files else caller
        prior = files
        expr = row["expr"]
        assert row["entry"] in ("invoke_dnf", "setup_dnf", "Dnf.setup")
        assert row["driver"] in ("install_packages", "setup")
        assert (row["entry"] == "invoke_dnf") == (2 not in files)
        assert (expr == "direct" and row["default"] is None) or (
            expr != "direct" and row["default"] is True
        )
        assert row["observations"] == [int(request(expr, row["default"], q)) for q in (37, 38, 39)]
        for key in [row["guard"], *row["forms"]]:
            digest(key)
        basic = {"caller", "guard", "write", "bug"}
        if callee != caller:
            basic.update(["new_config", "import"])
        if expr == "direct":
            basic.update(["release", "parser"])
        else:
            basic.add("default")
        if expr in ("direct", "minimum", "maximum"):
            basic.add("comparison")
        if expr not in ("direct", "omitted"):
            basic.add("argument")
        if "todo" in row["cites"]:
            basic.add("todo")
        assert set(row["cites"]) == basic
        for role, (k, n, h) in row["cites"].items():
            assert 0 < n <= files[k][0]
            digest(h)
            assert k == (
                callee if role in ("guard", "new_config", "default", "write", "bug") else caller
            )
        assert row["cites"]["guard"][1] < row["cites"]["write"][1]
        if last is not None:
            assert last < i
        last = i
    return versions


def rank(seq, target):
    return seq.index(target) + 1 if target in seq else 0


def routes(history, events, positions):
    pre = {t[0]: j for j, t in enumerate(events)}
    ranks = read(P / "fedora-search.jsonl")
    assert [r["pos"] for r in ranks] == list(CHANGES)
    for r in ranks:
        i = r["pos"]
        live = next(v for v in reversed(history) if v["pos"] < i)
        assert r["prev"] == events[i - 1][0] and r["at"] == live["pos"]
        assert r["paths"] == [events[j][0] for j in sorted(positions, reverse=True) if j < i]
        for field in ("paths", "first", "changes", "all_messages"):
            seq = r[field]
            assert len(set(seq)) == len(seq)
            if field != "all_messages":
                ordered = [pre[v] for v in seq]
                assert ordered == sorted(ordered, reverse=True) and max(ordered, default=0) < i
        assert set(r["changes"]) <= set(r["paths"]) and set(r["first"]) <= set(r["all_messages"])
        for loc in r["locations"]:
            k, n, h = live["cites"][loc["role"]]
            assert [k, n, h] == [loc["path"], loc["line"], loc["hash"]]
            assert pre[loc["first"]] < i and re.fullmatch("[0-9a-f]{40}", loc["normal"])
        for j in sorted({START} | {z for z in (1262, 1724) if z < i}):
            target = events[j][0]
            yield dict(
                pos=i,
                parent=i - 1,
                target=j,
                revision=target,
                all_prior=i - j,
                **{
                    key: rank(r[key], target)
                    for key in ("paths", "changes", "first", "all_messages")
                },
                first_blame="|".join(v["role"] for v in r["locations"] if v["first"] == target),
                normal_blame="|".join(v["role"] for v in r["locations"] if v["normal"] == target),
            )


def validate_branches(events):
    points = read(P / "fedora-branches.jsonl")
    assert [r["pos"] for r in points] == [START, *CHANGES]
    for r in points:
        i = r["pos"]
        assert events[i][0] == r["rev"] and r["contribution"] == BRANCH.get(i, r["rev"])
        for k in ("main", "detail", "diff"):
            digest(r[k])
        assert (r["commits"] > 1) == (i in BRANCH) == (r["main"] != r["detail"])
        assert r["lines"] and all(j > 0 and sign in ("+", "-") for j, sign, h in r["lines"])
        for j, s, h in r["lines"]:
            digest(h)


def time(t):
    return datetime.fromtimestamp(t, tz=timezone.utc).isoformat()


def build(write):
    events, positions = source()
    history = read(P / "fedora-versions.jsonl")
    versions = compare(history, events, positions)
    validate_branches(events)
    comparisons = list(routes(history, events, positions))
    by = {r["pos"]: r for r in history}
    rows = []
    segments = []
    for i in range(START, len(events)):
        if i in by:
            q = by[i]
        a, b, c = q["observations"]
        assert b == c
        if not rows or rows[-1]["expr"] != q["expr"]:
            segments.append(i)
        rev, stamp = events[i][:2]
        rows.append(
            dict(
                pos=i,
                revision=rev,
                utc=time(stamp),
                version=q["pos"],
                expr=q["expr"],
                f37=a,
                f38=b,
                f39=c,
                conflict=b,
            )
        )
    assert segments == [START, *CHANGES]
    assert [x["pos"] for x in rows if x["conflict"]] == [*range(1246, 1262), *range(1696, 1766)]
    intervals = []
    for a, b in [(1246, 1262), (1696, 1766), (1724, 1766)]:
        intervals.append(
            dict(
                start=a,
                end=b,
                integrations=b - a,
                elapsed=events[b][1] - events[a][1],
                start_time=time(events[a][1]),
                end_time=time(events[b][1]),
            )
        )
    report = dict(
        starts=segments,
        integrations=len(rows),
        versions=versions,
        checkpoints=len(history),
        violations=sum(v["conflict"] for v in rows),
        intervals=intervals,
        expressions=Counter(x["expr"] for x in rows),
        original_ranks={
            k: [v[k] for v in comparisons if v["target"] == START]
            for k in ("paths", "changes", "first", "all_messages")
        },
    )
    emit(P / "fedora-timeline.csv", csv_text(rows), write)
    emit(P / "fedora-ranks.csv", csv_text(comparisons), write)
    emit(P / "fedora-results.json", encode(report), write)
    print(report)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    build(p.parse_args().write)
