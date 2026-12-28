"""Map a single earlier statement to every citation in both reading strata."""

import argparse
import json
import re
from collections import Counter

if __package__:
    from .citation_labels import PAPER, labelled, sha
else:
    from citation_labels import PAPER, labelled, sha


def ordered(pairs, prefix, key):
    return sorted(pairs, key=lambda r: sha("|".join((prefix, r["project"], r[key]))))


def frame():
    with (PAPER / "citation-inputs.jsonl").open(encoding="utf-8") as f:
        cards = labelled([json.loads(t) for t in f])
    pairs = [r for r in cards if r["decision"] or r["category"] == "B"]
    by_commit = {}
    for r in pairs:
        sample = {k: r[k] for k in ["earlier", "old_body", "project", "old_date", "old_pos"]}
        assert by_commit.setdefault(r["earlier"], sample) == sample
    sources = ordered(by_commit.values(), "origin", "earlier")
    assert len(sources) == 421 and len(pairs) == 471
    index = {r["earlier"]: i for i, r in enumerate(sources, 1)}
    return sources, [dict(**r, origin=index[r["earlier"]]) for r in pairs]


def marks(section, valid, n):
    parsed = []
    for f in sorted((PAPER / "returns").glob(section + "-*.tsv")):
        assert f.stem == f"{section}-{len(parsed) + 1:04d}"
        for line in f.read_text(encoding="utf-8").splitlines():
            i, letter, ln, text = line.split("\t")
            assert i == str(len(parsed) + 1) and letter in valid and len(letter) == 1
            assert re.fullmatch("[1-9][0-9]*", ln)
            assert len(text) >= 16 and text.endswith(".")
            parsed.append(
                {
                    section: int(i),
                    section + "_line": int(ln),
                    section + "_code": letter,
                    section + "_note": text,
                }
            )
    assert len(parsed) == n, (section, len(parsed), n)
    return parsed


def claims():
    sources, pairs = frame()
    answers = marks("origin", "RGEU", len(sources))
    claimed = [dict(r, **answers[r["origin"] - 1]) for r in pairs]
    return claimed, ordered([r for r in claimed if r["origin_code"] in "RG"], "fate", "later")


def interpretable():
    rows, extra = claims()
    judgements = marks("fate", "SQLU", len(extra))
    indexed = {r["index"]: a for r, a in zip(extra, judgements)}
    missing = dict(fate=0, fate_line=0, fate_code="-", fate_note="")
    public = [
        "index",
        "project",
        "earlier",
        "later",
        "grade",
        "origin",
        "origin_code",
        "origin_line",
        "origin_note",
    ]
    out = [dict({k: r[k] for k in public}, **indexed.get(r["index"], missing)) for r in rows]
    return out, ordered([r for r in out if r["fate_code"] in "SQ"], "evidence", "later")


def count(rows):
    def tally(xs):
        return dict(sorted(Counter(xs).items()))

    return dict(
        n=len(rows),
        projects=len({r["project"] for r in rows}),
        earlier=len({r["earlier"] for r in rows}),
        claims=sum(r["origin_code"] in "RG" for r in rows),
        directed=sum(r["fate_code"] in "SQ" for r in rows),
        original=sum(r["grade"][1] == "1" for r in rows),
        origins=tally(r["origin_code"] for r in rows),
        fates=tally(r["fate_code"] for r in rows),
        prior=tally(r["grade"][1] + r["origin_code"] for r in rows),
        intersections=tally(r["origin_code"] + r["fate_code"] for r in rows),
        cases=[r["index"] for r in rows if r["fate_code"] in "SQ"],
    )


def summary(rows):
    result = {}
    for label, codes in [
        ("engineering", "FCK"),
        ("revert", "B"),
        ("all", "FCKB"),
        ("fix", "F"),
        ("change", "C"),
        ("keep", "K"),
    ]:
        batch = [r for r in rows if r["grade"][0] in codes]
        result[label] = count(batch)
        result[label + "_without_django"] = count(
            [r for r in batch if r["project"] != "django/django"]
        )
        result[label + "_prior"] = count([r for r in batch if r["grade"][1] == "1"])
    return result


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--first", action="store_true")
    a = p.parse_args()
    if a.first:
        print("Scheduled", len(claims()[1]))
    else:
        data, relevant = interpretable()
        results = summary(data)
        print("Directed", len(relevant), results["engineering"]["fates"])
        emit_table("cited-claims", data, a.write)
        check(
            "cited-assessment.json", json.dumps(results, indent=2, sort_keys=True) + "\n", a.write
        )
