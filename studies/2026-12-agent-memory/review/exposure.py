"""Independent enrollment and descriptive accounting for the L relevance census."""

import collections
import csv
import hashlib
import json

if __package__:
    from .portfolios import P, read, read_all
else:
    from portfolios import P, read, read_all


def frame():
    indexed = read_all(read(P / "accumulation.jsonl"), True)[2]
    selected = [x for x in indexed if x["target"] or x["first"]["read"] or x["wider"]["read"]]
    assert len(selected) == 232 and len({x["id"] for x in selected}) == 173
    assert len({x["project"] for x in selected}) == 32
    assert sum(bool(x["code"]) for x in selected) == 15

    def key(x):
        return (bool(x["code"]), hashlib.sha256((x["id"] + "|" + x["prior"]).encode()).hexdigest())

    return sorted(selected, key=key)


def paths(x):
    return dict(
        structural=int(x["target"]),
        shared_line=int(x["line"]),
        reference=int(x["ref"]),
        ranked=int(x["search"]),
        narrow=int(x["first"]["read"]),
        wide=int(x["wider"]["read"]),
        wide_lookup=int(x["wider"]["lookup"]),
        wide_file=int(x["wider"]["full"]),
    )


def previous():
    return {(x["id"], x["earlier"]): x for x in read(P / "content-review.csv")}


def counts(rows):
    acted = [r for r in rows if r["assessment"] in ("preserve", "revise")]
    unknown = [r for r in rows if r["assessment"] == "uncertain"]
    return dict(
        n=len(rows),
        jobs=len({r["id"] for r in rows}),
        labels=dict(collections.Counter(r["assessment"] for r in rows)),
        support=dict(collections.Counter(r["support"] for r in acted)),
        confirmed=len(acted),
        confirmed_jobs=len({r["id"] for r in acted}),
        upper=len(acted) + len(unknown),
        upper_jobs=len({r["id"] for r in acted + unknown}),
    )


def summarize(rows):
    out = {"all": counts(rows)}
    for title, group in [
        ("structural", [r for r in rows if int(r["structural"])]),
        ("shared_line", [r for r in rows if int(r["shared_line"])]),
        ("reference", [r for r in rows if int(r["reference"])]),
        ("unmarked", [r for r in rows if not int(r["structural"])]),
        ("returned", [r for r in rows if int(r["narrow"]) or int(r["wide"])]),
    ]:
        out[title] = counts(group)
        for key in ("narrow", "wide", "wide_lookup", "wide_file", "ranked"):
            out[title + "_" + key] = counts([r for r in group if int(r[key])])
            if key == "ranked":
                continue
            out[title + "_" + key + "_extra"] = counts(
                [r for r in group if int(r[key]) and not int(r["ranked"])]
            )
            out[title + "_" + key + "_union"] = counts(
                [r for r in group if int(r[key]) or int(r["ranked"])]
            )
    return out


def check():
    assigned = frame()
    earlier = previous()
    raw = []
    for file in sorted((P / "exposure").glob("*.tsv")):
        with file.open(encoding="utf-8") as f:
            raw.extend(list(csv.reader(f, delimiter="\t")))
    original = read(P / "exposure-review.csv")
    plan = read(P / "exposure.jsonl")
    proofs = read(P / "exposure-evidence.jsonl")
    links = collections.defaultdict(list)
    for ref in proofs:
        links[ref["number"]].append(ref["ref"])
    assert len(raw) == 217 and len(original) == len(assigned) == len(plan) == 232
    cols = ["assessment", "support", "evidence", "interpretation"]
    for i, r in enumerate(original):
        n = i + 1
        sample = assigned[i]
        assert (r["id"], r["earlier"]) == (sample["id"], sample["prior"])
        assert r["sha256"] == plan[i]["sha256"] and r["project"] == sample["project"]
        assert r["evidence"].split() == links[n]
        for k, v in paths(sample).items():
            assert r[k] == str(v)
        if i < 217:
            assert raw[i] == [str(n)] + [r[c] for c in cols]
        else:
            first = earlier[r["id"], r["earlier"]]
            assert all(r[k] == first[k] for k in cols)
    stats = summarize(original)
    assert stats == json.loads((P / "exposure-results.json").read_text())
    print("Checked", len(original), "relationships and", len(proofs), "citations.")
    for title in ("structural", "returned_wide", "returned_wide_extra"):
        print(title, stats[title])


if __name__ == "__main__":
    check()
