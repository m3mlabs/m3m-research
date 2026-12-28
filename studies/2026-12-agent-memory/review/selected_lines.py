"""Separate literal availability of the chosen line from fidelity and eventual selection."""

import argparse
import json

from slate_checks import table
from slate_orders import digest
from slate_support import KINDS, ratings
from threads import check
from verify import load, records, rows


def lines():
    items, views, labels, _ = ratings()
    seen = {r["head"]: r["pieces"] for r in records("slate-material")}
    raw = {r["head"]: r["log"] for r in records("slate-material") if "log" in r}
    notes = {r["head"]: r for r in records("slate-writes")}
    cards = records("selected-lines")
    assert len(cards) == len(items) == len({r["head"] for r in cards}) == 343
    for d in cards:
        head = d["head"]
        point = items[head]
        assert d["raw"] == raw[head] and d["origin"] == int(point["origin_line"])
        assert d["size"] >= 1 and set(d["views"]) == set(KINDS)
        digest(d["line"])
        r = dict(
            head=head,
            project=point["project"],
            claim=point["origin_code"],
            line=d["origin"],
            subject=int(d["origin"] == 1),
            message_cut=int(seen[head]["message"]["truncated"]),
            note_cut=int(notes[head]["cut"]),
            writer_cap=int(notes[head]["metrics"]["finish"] == "token_cap"),
        )
        for k in KINDS:
            actual = d["views"][k]
            assert [a[:2] for a in actual] == views[head, k]["lines"]
            points = []
            for pos, width, trimmed, word in actual:
                assert width >= trimmed > 0
                digest(word)
                if word == d["line"]:
                    assert trimmed == d["size"]
                    points.append(str(pos))
            r["match_" + k] = ",".join(points)
            r[k] = int(labels[head, k]["mark"] == "D")
            if k != "header" and r["match_header"]:
                assert r["match_" + k]
        yield r


def describe(group):
    return dict(
        n=len(group),
        subjects=sum(r["subject"] for r in group),
        copies={k: sum(bool(r["match_" + k]) for r in group) for k in KINDS},
        direct={k: sum(r[k] for r in group) for k in KINDS},
        note_only=sum(r["note"] and not r["excerpt"] for r in group),
        excerpt_only=sum(r["excerpt"] and not r["note"] for r in group),
    )


def research(data):
    sections = dict(
        all=lambda r: True,
        subject=lambda r: r["subject"],
        body=lambda r: not r["subject"],
        copied=lambda r: r["match_excerpt"],
        other=lambda r: not r["match_excerpt"],
        given=lambda r: r["header"],
        additional=lambda r: not r["header"],
        clipped=lambda r: r["note_cut"],
        fits=lambda r: not r["note_cut"],
        long=lambda r: r["message_cut"],
        short=lambda r: not r["message_cut"],
        cap=lambda r: r["writer_cap"],
        finished=lambda r: not r["writer_cap"],
    )
    return {k: describe([r for r in data if pred(r)]) for k, pred in sections.items()}


def subsequent(data):
    target = [r for r in data if r["fate"] in ("S", "Q")]
    out = dict(n=len(data), used=len(target), offered=sum(bool(r["mark_source"]) for r in target))
    for arm in ("excerpt", "note", "source", "both"):
        selected = [r for r in target if r[arm] == "1"]
        if arm == "both":
            codes = [("D" if "D" in (r["mark_source"], r["mark_note"]) else "-") for r in selected]
        else:
            codes = [r["mark_" + arm] for r in selected]
        source = [r["mark_source"] == "D" for r in selected]
        out[arm] = dict(
            choices=len(selected),
            direct=codes.count("D"),
            open=sum(source),
            rescued=sum(s and v != "D" for s, v in zip(source, codes)),
            either=sum(s or v == "D" for s, v in zip(source, codes)),
        )
    return out


def run(write):
    data = list(lines())
    table("selected-lines", data, write)
    cases = rows("slate-choices")
    baseline = load("slate-joint")["main"]
    roster = {int(r["reading"]): r for r in rows("slate-support")}
    same = roster[701]["head"]
    assert roster[494]["head"] == same and roster[701]["kind"] != roster[494]["kind"]
    out = {}
    for name, drop in (
        ("original", set()),
        ("exposed", {same}),
        ("broad", {same} | {roster[i]["head"] for i in range(1, 15)}),
    ):
        keep = [r for r in data if r["head"] not in drop]
        result = dict(
            omitted=sorted(drop),
            all=research(keep),
            R=research([r for r in keep if r["claim"] == "R"]),
            G=research([r for r in keep if r["claim"] == "G"]),
        )
        assert len(keep) == 343 - len(drop)
        for period in ("past", "recent"):
            p = subsequent([r for r in cases if r["period"] == period and r["older"] not in drop])
            if not drop:
                for arm in ("excerpt", "note", "source", "both"):
                    target = baseline[period]["used"][arm]
                    assert (
                        p[arm]["direct"] == target["joint"]
                        and p[arm]["choices"] == target["chosen"]
                    )
            result[period] = p
        out[name] = result
        print(name, result["all"]["all"]["n"], result["all"]["all"]["direct"])
    check("selected-lines.json", json.dumps(out, sort_keys=True, indent=2) + "\n", write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
