"""Recover the mixed presentation order and link each reading to a local line."""

import argparse
import csv
import io
import json
import re
from collections import Counter, defaultdict

if __package__:
    from .citation_frame import PAPER, sha
    from .slate_orders import digest
    from .statement_gaps import jobs
    from .threads import check
    from .verify import records
else:
    from citation_frame import PAPER, sha
    from slate_orders import digest
    from statement_gaps import jobs
    from threads import check
    from verify import records


KINDS = ("header", "excerpt", "source", "note")
NAMES = ("support", "reread")


def roster():
    items = {}
    for s, t in jobs():
        if 1 <= s["original"] <= 5 and t["origin_code"] in "RG":
            k = s["older"]
            row = {
                a: t[a] for a in ("project", "origin", "origin_line", "origin_note", "origin_code")
            }
            assert items.setdefault(k, row) == row
    assert len(items) == 343
    return items


def order(items, label):
    assert label in NAMES
    sequence = sorted(
        ((rev, kind) for rev in items for kind in KINDS), key=lambda v: sha("|".join([label, *v]))
    )
    assert len(sequence) == 1372
    return sequence if label == "support" else sequence[:138]


def form(s):
    return dict(
        text=sha(s),
        canonical=sha(s.rstrip()),
        lines=[[i, len(t)] for i, t in enumerate(s.split("\n"), 1) if t.strip()],
    )


def views(items):
    records_ = records("slate-views")
    v = {(r["head"], r["kind"]): r for r in records_}
    assert list(v) == order(items, "support") and len(v) == len(records_)
    for pos, ((rev, kind), r) in enumerate(v.items(), 1):
        assert r["pos"] == pos and r["claim"] == sha(items[rev]["origin_note"])
        for k in ("canonical", "text", "claim"):
            digest(r[k])
        last = 0
        for line, n in r["lines"]:
            assert n >= 1 and line > last
            last = line
        if kind != "header":
            header = v[rev, "header"]["lines"]
            assert r["lines"][: len(header)] == header
    return v


def annotations(items, v, label):
    planned = order(items, label)
    seen = {}
    for path in sorted((PAPER / "returns").glob(label + "-*.tsv")):
        assert path.stem == f"{label}-{len(seen) + 1:04d}", path.name
        for row in path.read_text(encoding="utf-8").splitlines():
            n, code, conflict, distort, places, why = row.split("\t")
            assert int(n) == len(seen) + 1
            rev, kind = key = planned[len(seen)]
            assert re.fullmatch("[DPNCU]", code)
            assert conflict in ("0", "1") and (conflict == "0" or code == "D")
            assert distort in ("0", "1")
            lines = [] if places == "-" else list(map(int, places.split(",")))
            assert lines or (code in "NU" and distort == "0")
            assert len(set(lines)) == len(lines) and set(lines) <= dict(v[key]["lines"]).keys(), (
                label,
                n,
                places,
            )
            assert len(why) >= 14 and why.endswith("."), (label, n, why)
            seen[key] = dict(
                head=rev,
                kind=kind,
                reading=int(n),
                mark=code,
                opposed=int(conflict),
                distortion=int(distort),
                lines=places,
                justification=why,
            )
    assert list(seen) == planned, (label, len(seen))
    return seen


def comparison(items, first, second, v):
    changes = Counter()
    for k, y in second.items():
        x = first[k]
        changes[x["mark"] + y["mark"]] += 1
    equal = defaultdict(list)
    for k, r in v.items():
        equal[k[0], r["canonical"]].append(first[k]["mark"])
    repeated = [w for w in equal.values() if len(w) > 1]
    return dict(
        n=len(second),
        changes=changes,
        exact=sum(first[k]["mark"] == r["mark"] for k, r in second.items()),
        direct=sum((first[k]["mark"] == "D") == (r["mark"] == "D") for k, r in second.items()),
        distortion=sum(first[k]["distortion"] == r["distortion"] for k, r in second.items()),
        identical=len(repeated),
        inconsistent=sum(len(set(x)) > 1 for x in repeated),
        conflicts=dict(Counter(k[1] for k, r in first.items() if r["opposed"])),
        by_type={
            t: distribution({k: v for k, v in first.items() if items[k[0]]["origin_code"] == t})
            for t in "RG"
        },
        original=distribution(first),
        second=distribution({**first, **second}),
    )


def distribution(labels):
    heads = sorted({k[0] for k in labels})
    out = {}
    for kind in KINDS:
        out[kind] = dict(
            counts=Counter(labels[r, kind]["mark"] for r in heads),
            distortions=sum(labels[r, kind]["distortion"] for r in heads),
            opposition=sum(labels[r, kind]["opposed"] for r in heads),
        )
    for left, right in [
        ("header", "excerpt"),
        ("header", "note"),
        ("header", "source"),
        ("excerpt", "note"),
        ("source", "note"),
        ("excerpt", "source"),
    ]:
        out[left + "_" + right] = dict(
            Counter(labels[r, left]["mark"] + labels[r, right]["mark"] for r in heads)
        )
    out["either"] = sum(
        "D" in (labels[r, "source"]["mark"], labels[r, "note"]["mark"]) for r in heads
    )
    out["mixed"] = sum(
        {labels[r, "source"]["mark"], labels[r, "note"]["mark"]} == {"D", "C"} for r in heads
    )
    out["n"] = len(heads)
    return out


def detailed(items, v, first, second):
    for (rev, kind), d in first.items():
        r = second.get((rev, kind), {})
        yield dict(
            **items[rev],
            **d,
            display=v[rev, kind]["text"],
            **{
                "again_" + k: r.get(k, "")
                for k in ("reading", "mark", "opposed", "distortion", "lines", "justification")
            },
        )


def ratings():
    items = roster()
    v = views(items)
    return items, v, *(annotations(items, v, name) for name in NAMES)


def emit(write):
    items, v, x, y = ratings()
    report = comparison(items, x, y, v)
    rows = list(detailed(items, v, x, y))
    f = io.StringIO()
    c = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    c.writeheader()
    c.writerows(rows)
    check("slate-support.csv", f.getvalue(), write)
    check("slate-support.json", json.dumps(report, sort_keys=True, indent=2) + "\n", write)
    print("Repeat", report["n"], "exact", report["exact"], "direct", report["direct"])
    print("Direct support on", len(items), {k: report["original"][k]["counts"]["D"] for k in KINDS})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--plan", action="store_true")
    p.add_argument("--inputs", action="store_true")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    if a.plan or a.inputs:
        items = roster()
        print("Sources", len(items), *[len(order(items, name)) for name in NAMES])
        if a.inputs:
            print("Views", len(views(items)))
    else:
        emit(a.write)
