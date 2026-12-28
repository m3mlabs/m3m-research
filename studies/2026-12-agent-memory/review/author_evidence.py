"""Separate access to an old revision from seeing a cited line and a statement."""

import argparse
from collections import Counter
from itertools import product

if __package__:
    from . import distance as locate
else:
    import distance as locate


P, read, key = locate.P, locate.read, locate.key
KINDS = ("preserve", "revise")
METHODS = ("issue", "edit")
ROUTES = ("read", "lookup", "full")
ORIGINS = {
    **{n: n for n in locate.SOURCE.values()},
    "issue-screen": "issue-screen",
    "alerts": "alert",
    "file-control": "control",
}


def verified():
    claims = {
        key(r): r
        for r in read(P / "inventory.csv")
        if int(r["calendar"]) and r["assessment"] in KINDS
    }
    author = {key(r): r for r in read(P / "author-cases.csv")}
    assert len(claims) == 520 and author.keys() == claims.keys()
    original = read(P / locate.FILE)
    extra = read(P / "author-citations.jsonl")
    refs = {key(r): r for r in original + extra}
    assert len(original) == 334 and len(extra) == 75 and len(refs) == 409
    assert refs.keys() == {p for p, x in claims.items() if x["support"] == "code"}
    anchors = {
        (o, r["number"], r["ref"]): r["sha256"]
        for o, file in ORIGINS.items()
        for r in read(P / (file + "-evidence.jsonl"))
    }
    visits = {
        "issue": {v["id"]: v for v in read(P / "issue-locations.jsonl")},
        "edit": locate.calendar(),
    }
    for pair, t in sorted(claims.items()):
        c = author[pair]
        assert (c["evidence"], c["source"]) == (t["assessment"], t["support"])
        row = {k: t[k] for k in ("id", "earlier", "project", "reading", "assessment", "support")}
        row.update(
            prior=int(c["history"]),
            depth=int(c["depth"] or 0),
            strict=int(c["strict"]),
            point=int(c["point"]),
            valid=int(c["saved"]),
            supported=int(c["supported"]),
        )
        row.update(
            {m + "_" + d: int(c["chosen_" + m + "_" + d]) for m, d in product(METHODS, ROUTES)}
        )
        item = refs.get(pair)
        if item:
            assert item["origin"] == t["reading"] and item["dossier"] == t["sha256"]
            assert item["number"] == int(t["number"]) and item["revision"] == t["checkout"]
            assert locate.docket(t) == [a["ref"] for a in item["citations"]]
            for a in item["citations"]:
                assert (
                    a["line"] > 0 and a["text"] == anchors[t["reading"], int(t["number"]), a["ref"]]
                )
        row["cited"] = len(item["citations"]) if item else 0
        for method in METHODS:
            where = visits[method][t["id"]]
            assert where["commit"] == t["checkout"]
            if item:
                hits = locate.classify(
                    dict(t, automatic=row[method + "_read"], regional=row[method + "_lookup"]),
                    where,
                    item["citations"],
                )
                assert hits["physical"] == len(item["citations"])
            for k in ("visible", "nearest", "distance", "all_visible", "other_files"):
                row[method + "_" + k] = hits[k] if item else ""
        yield row


def scope(rows):
    return dict(
        pairs=len(rows),
        jobs=len({r["id"] for r in rows}),
        sources=len({r["earlier"] for r in rows}),
    )


def channels(items, kind, method, route):
    population = [r for r in items if r["assessment"] == kind]
    passed = [r for r in population if r["strict"] and r[method + "_" + route]]
    code = [r for r in passed if r["support"] == "code"]
    current = {r["id"] for r in population if r["prior"]}
    extra = [r for r in passed if not r["prior"]]
    new = [r for r in extra if r["support"] == "code" and not r["issue_visible"]]
    return dict(
        known=scope(population),
        qualified=scope(passed),
        support=Counter(r["support"] for r in passed),
        code=scope(code),
        view=Counter(r[method + "_nearest"] for r in code),
        prior_jobs=len(current),
        beyond=scope(extra),
        first_job=scope([r for r in extra if r["id"] not in current]),
        outside_short_and_lines=scope(new),
        also_no_deep=scope([r for r in new if not r["depth"]]),
        line_gap=Counter(r["issue_nearest"] for r in new),
        depths=sorted(r["depth"] for r in new),
    )


def main(write):
    contacts = list(verified())
    old = {
        (key(r), r["method"]): r
        for r in read(P / "issue-pairs.csv")
        if int(r["cited_lines"]) and r["method"] in METHODS
    }
    assert len(old) == 668
    for r, m in product(contacts, METHODS):
        a = old.pop((key(r), m), None)
        if a:
            assert r["cited"] == int(a["cited_lines"])
            assert r[m + "_visible"] == int(a["returned_lines"])
    assert not old
    out = {
        a + "_" + b + "_" + c: channels(contacts, a, b, c)
        for a, b, c in product(KINDS, METHODS, ROUTES)
    }
    locate.emit(P / "author-lines.csv", locate.csv_text(contacts), write)
    locate.emit(P / "author-access.json", locate.encode(out), write)
    print("Pairs", len(contacts), "cited lines", sum(r["cited"] for r in contacts))
    print(out["preserve_issue_lookup"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
