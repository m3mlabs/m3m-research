"""Where were the previously cited lines relative to the same short scripted reads?"""

import argparse
import re
from collections import Counter, defaultdict

if __package__:
    from .inspection import csv_text
    from .path_review import key
    from .portfolios import P, emit, encode, read
else:
    from inspection import csv_text
    from path_review import key
    from portfolios import P, emit, encode, read

FILE = "distance-citations.jsonl"
SOURCE = {
    "content-review": "content",
    "exposure-review": "exposure",
    "path-review": "path-review",
    "inspection": "inspection",
}
NEAR = ("inside", "within100", "farther", "elsewhere", "unknown")


def docket(row):
    return [p for p in row["evidence"].split() if p.startswith("B")]


def calendar():
    groups = read(P / "accumulation.jsonl")
    visits = {r["id"]: r for g in groups for r in g["readers"]}
    assert len(visits) == 952 and sum(len(r["cells"]) for r in visits.values()) == 1419
    return visits


def population():
    cases = [r for r in read(P / "inspection-pairs.csv") if r["calendar"] == "1"]
    assert len(cases) == 1924 and len(set(key(r) for r in cases)) == 1924
    return [r for r in cases if r["assessment"] in ("preserve", "revise")]


def inspections():
    pairs = population()
    assert Counter(r["support"] for r in pairs) == dict(request=65, discussion=12, code=334)
    return sorted([r for r in pairs if r["support"] == "code"], key=key)


def distance(cells, path, line):
    if line == 0:
        return "unknown", -1
    gaps = [max(0, c["start"] - line, line - c["end"]) for c in cells if c["path"] == path]
    if not gaps:
        return "elsewhere", -1
    gap = min(gaps)
    return ("inside" if not gap else "within100" if gap <= 100 else "farther"), gap


def classify(row, visit, items):
    bands = Counter()
    paths = set()
    tests = 0
    gaps = []
    for x in items:
        path, number = x["path"], x["line"]
        assert path and number >= 0 and x["test"] in (0, 1)
        assert re.fullmatch("[a-f0-9]{64}", x["sha"])
        for c in visit["cells"]:
            if path == c["path"]:
                assert x["sha"] == c["sha"]
        band, count = distance(visit["cells"], path, number)
        bands[band] += 1
        if count >= 0:
            gaps.append(count)
        if number:
            tests += x["test"]
            paths.add(path)
    measured = len(items) - bands["unknown"]
    nearest = next(b for b in NEAR if bands[b])
    complete = int(bool(measured) and not bands["unknown"])
    return dict(
        id=row["id"],
        earlier=row["earlier"],
        project=row["project"],
        decision=row["assessment"],
        automatic=int(row["automatic"]),
        regional=int(row["regional"]),
        citations=len(items),
        physical=measured,
        files=len(paths),
        tests=tests,
        nearest=nearest,
        distance=min(gaps) if gaps else "",
        visible=bands["inside"],
        all_visible=int(complete and bands["inside"] == measured),
        any_out=int(complete and bands["inside"] < measured),
        all_out=int(complete and bands["inside"] == 0),
        other_files=int(complete and bands["elsewhere"] == measured),
    )


def evaluated():
    reviews = {}
    for group in SOURCE.values():
        proofs = read(P / (group + "-evidence.jsonl"))
        reviews[group] = {(v["number"], v["ref"]): v["sha256"] for v in proofs}
    visits = calendar()
    pairs = inspections()
    locations = read(P / FILE)
    assert len(locations) == len(pairs)
    for pair, record in zip(pairs, locations):
        k = key(pair)
        assert k == key(record) and record["dossier"] == pair["sha256"]
        assert SOURCE[pair["census"]] == record["origin"]
        assert int(pair["number"]) == record["number"]
        visit = visits[k[0]]
        assert visit["commit"] == record["revision"]
        listed = record["citations"]
        assert docket(pair) == [c["ref"] for c in listed]
        for c in listed:
            assert c["text"] == reviews[record["origin"]][record["number"], c["ref"]]
        yield classify(pair, visit, listed)


def size(rows):
    return dict(pairs=len(rows), jobs=len({r["id"] for r in rows}))


def tabulate(rows):
    bins = {}
    by_job = defaultdict(list)
    for r in rows:
        by_job[r["id"]].append(r)
    for label in NEAR:
        q = [r for r in rows if r["nearest"] == label]
        bins[label] = size(q)
        bins[label]["nearest_jobs"] = sum(
            min((r["nearest"] for r in group), key=NEAR.index) == label for group in by_job.values()
        )
    summary = dict(
        n=size(rows),
        bands=bins,
        tests=size([r for r in rows if r["tests"]]),
        tests_only=size([r for r in rows if r["tests"] and r["tests"] == r["physical"]]),
        header=size([r for r in rows if r["physical"] != r["citations"]]),
        same_file=size([r for r in rows if r["distance"] != ""]),
    )
    for column in ("all_visible", "any_out", "all_out", "other_files"):
        summary[column] = size([r for r in rows if r[column]])
    summary["only_out"] = sum(all(r["all_out"] for r in group) for group in by_job.values())
    return summary


def forecast(cases):
    ratings = {key(r): r for r in read(P / "forecast-cases.csv")}
    assert set(ratings) == {key(r) for r in population()} and len(ratings) == 411
    for x in cases:
        r = ratings[key(x)]
        assert r["evidence"] == "code" and r["kind"] == x["decision"]
    result = {}
    for policy in ("first", "chosen"):
        for route in ("read", "lookup"):
            name = policy + "_" + route
            full = [
                x
                for x in cases
                if x["decision"] == "preserve"
                and int(ratings[key(x)]["strict"])
                and int(ratings[key(x)][name])
            ]
            result[name] = tabulate(full)
    return result


def main(args):
    tests()
    cases = list(evaluated())
    totals = {"all": tabulate(cases)}
    for k in ("preserve", "revise"):
        totals[k] = tabulate([r for r in cases if r["decision"] == k])
    for k in ("automatic", "regional"):
        totals[k] = tabulate([r for r in cases if r[k]])
    emit(P / "distance-pairs.csv", csv_text(cases), args.write)
    emit(P / "distance-results.json", encode(totals), args.write)
    if not args.before:
        handoffs = forecast(cases)
        emit(P / "distance-forecast.json", encode(handoffs), args.write)
        for k, v in handoffs.items():
            print("Statement", k, v["n"], "all out", v["all_out"], "other files", v["other_files"])
    for k, v in totals.items():
        print(k, v["n"], "inside", v["bands"]["inside"], "all outside", v["all_out"])


def tests():
    cells = [dict(path="x", start=5, end=25, sha="c" * 64)]
    assert [distance(cells, "x", i) for i in [0, 4, 5, 25, 26, 125, 126]] == [
        ("unknown", -1),
        ("within100", 1),
        ("inside", 0),
        ("inside", 0),
        ("within100", 1),
        ("within100", 100),
        ("farther", 101),
    ]
    assert distance(cells, "y", 8) == ("elsewhere", -1)
    r = dict(id="j", earlier="p", project="p", assessment="preserve", automatic=1, regional=1)
    items = [
        dict(path="x", line=4, test=0, sha="c" * 64),
        dict(path="y", line=22, test=1, sha="d" * 64),
    ]
    row = classify(r, {"cells": cells}, items)
    assert row["all_out"] and row["tests"] == 1 and not row["other_files"]
    inside = classify(r, {"cells": cells}, [dict(items[0], line=5), items[1]])
    assert not inside["all_out"] and inside["any_out"] and inside["visible"] == 1
    pair = tabulate([row, inside])
    assert pair["only_out"] == 0 and pair["all_out"]["jobs"] == 1
    assert pair["bands"]["inside"]["nearest_jobs"] == pair["n"]["jobs"] == 1


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--before", action="store_true", help="Do not join forecast results")
    main(cli.parse_args())
