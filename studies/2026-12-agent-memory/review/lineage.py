"""Verification from released SHA-1 identifiers for each inspected source line."""

import argparse
import csv
import io
import re
from collections import Counter, defaultdict

if __package__:
    from .portfolios import P, distribution, emit, encode, read, read_all
else:
    from portfolios import P, distribution, emit, encode, read, read_all

METHODS = (
    "discussions",
    "also_cited",
    "also_five",
    "also_all",
    "also_recent",
    "also_catalogued",
    "blame",
    "recent",
    "wide",
    "lookup",
)
PAIRS = ("preserve", "revise")


def check(r, w):
    assert [b["cell"] for b in w["windows"]] == r["cells"] and w["rev"] == r["commit"]
    owners, recent = [], set()
    for span in w["windows"]:
        c = span["cell"]
        seq = span["owners"]
        histories = span["log"]
        assert 0 < len(seq) == min(c["end"], span["length"]) - c["start"] + 1
        assert len(set(histories)) == len(histories) and 1 <= len(histories) <= 5
        assert all(re.fullmatch("[a-f0-9]{40}", obj) for obj in seq + histories)
        owners.extend(seq)
        recent.update(histories)
    return [c for c, _ in Counter(owners).most_common()], recent, len(owners)


def tabulate(group):
    def count(f):
        return {k: sum(f(v, k) for v in group) for k in METHODS}

    def jobs(f):
        return {k: len({v["id"] for v in group if f(v, k)}) for k in METHODS}

    return dict(
        n=len(group),
        jobs=len({e["id"] for e in group}),
        reached=count(lambda e, k: e[k]),
        extra=count(lambda e, k: e["wide"] and not e[k]),
        extra_jobs=jobs(lambda e, k: e["wide"] and not e[k]),
        reached_jobs=jobs(lambda e, k: e[k]),
        union_jobs=jobs(lambda e, k: e[k] or e["wide"]),
        extra_lookup=count(lambda e, k: e["lookup"] and not e[k]),
    )


def assess():
    writers, readers, work, calendar = read_all(read(P / "accumulation.jsonl"), True)
    rows = read(P / "git-routes.jsonl")
    labels = {(q["id"], q["earlier"]): q for q in read(P / "exposure-review.csv")}
    assert len(rows) == len(readers) == 952 and len(labels) == 232
    assert {w["id"] for w in rows} == set(readers) and sum(len(w["windows"]) for w in rows) == 1419
    metrics = defaultdict(list)
    aggregates = {}
    for row in rows:
        job = row["id"]
        order, recent, n = check(readers[job], row)
        current = {writers[x]["commit"] for x in calendar[job]["prior"]}
        domain = [n for n in order if n in current]
        aggregates[job] = set(order), recent, set(order[:5]), set(domain[:5])
        for k, val in {
            "attributed_lines": n,
            "log": len(recent),
            "blame": len(order),
            "five": len(order[:5]),
            "catalogued": len(domain[:5]),
            "git_union": len(set(order) | recent),
            "git_union_known": len((set(order) | recent) & current),
        }.items():
            metrics[k].append(val)
    out = []
    for r in work:
        job = r["id"]
        record = labels.get((job, r["prior"]), {})
        assert bool(record) == (r["wider"]["read"] or r["first"]["read"] or r["target"])
        rev = writers[r["slot"]]["commit"]
        order, recent, five, catalogued = aggregates[job]
        cited = r["search"] or r["ref"]
        row = dict(
            id=job,
            project=r["project"],
            earlier=r["prior"],
            mark=int(r["target"]),
            number=record.get("number", ""),
            label=record.get("assessment", ""),
            discussions=int(r["search"]),
            also_cited=int(cited),
            also_five=int(cited or rev in five),
            also_all=int(cited or rev in order),
            also_recent=int(cited or rev in order or rev in recent),
            also_catalogued=int(cited or rev in catalogued),
            blame=int(rev in order),
            recent=int(rev in recent),
            wide=int(r["wider"]["read"]),
            lookup=int(r["wider"]["lookup"]),
        )
        assert row["also_five"] <= row["also_catalogued"] <= row["also_all"] <= row["also_recent"]
        out.append(row)
    assert len(out) == 19398
    groups = {
        "calendar": out,
        "unassessed": [e for e in out if not e["label"]],
        "assessed": [e for e in out if e["label"]],
        "structural": [e for e in out if e["mark"]],
        "structural_action": [e for e in out if e["mark"] and e["label"] in PAIRS],
        "returned": [e for e in out if e["wide"]],
        "judged": [e for e in out if e["label"] in PAIRS],
        "outside": [e for e in out if e["label"] in PAIRS and e["wide"] and not e["discussions"]],
        **{k: [e for e in out if e["label"] == k] for k in PAIRS},
    }
    summaries = {k: tabulate(g) for k, g in groups.items()}
    assert summaries["calendar"]["extra"]["discussions"] == 64
    assert summaries["judged"]["extra"]["discussions"] == summaries["outside"]["n"] == 31
    assert summaries["structural"]["extra"]["discussions"] == 13
    for k in METHODS:
        assert summaries["calendar"]["extra"][k] == summaries["assessed"]["extra"][k]
    report = dict(groups=summaries, costs={k: distribution(v) for k, v in metrics.items()})
    return report, out


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    report, out = assess()
    emit(P / "git-route-results.json", encode(report), args.write)
    body = io.StringIO()
    writer = csv.DictWriter(body, fieldnames=list(out[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(out)
    emit(P / "git-route-coverage.csv", body.getvalue(), args.write)
    for k in ("calendar", "structural", "judged", "preserve", "revise"):
        x = report["groups"][k]
        print(k, x["n"], "increment over alternatives", list(x["extra"].values()))
    print("Distinct Git candidates", report["costs"]["git_union"])
