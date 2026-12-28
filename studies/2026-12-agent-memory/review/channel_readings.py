"""Verify the two isolated readings of public reports about other channels."""

import argparse
import re
from collections import Counter

if __package__:
    from .channel_frame import ROUNDS, SOURCES, P, isolated, population, repeat, select, sha
    from .portfolios import emit, encode, read
    from .prediction import csv_text
else:
    from channel_frame import ROUNDS, SOURCES, P, isolated, population, repeat, select, sha
    from portfolios import emit, encode, read
    from prediction import csv_text

CODE = "RSPUN"
ORIGIN = "CTMO?"
POINT = ("R", "S")


def screen():
    rows = []
    for i, (r, d) in enumerate(zip(population(), read(P / "channel-frame.jsonl")), 1):
        signature, length, lines, hits = d
        assert re.fullmatch("[a-f0-9]{64}", signature)
        assert r.setdefault("sha", signature) == signature
        assert r.setdefault("lines", lines) == lines and 0 < lines <= length + 1
        assert hits == sorted(hits)
        assert all(0 <= a < b <= length and c in (0, 1, 2) for a, b, c in hits)
        rows.append(dict(r, length=length, matches=hits))
    assert len(rows) == 151150 and len({r["url"] for r in rows}) == 151150
    return rows


def inventory(rows, second=False):
    source = "repeat" if second else "cards"
    reports = read(P / ("channel-" + source + ".jsonl"))
    assert len(rows) == len(reports)
    links = read(P / "channel-hints.jsonl")
    by_key = {r["sig"]: r for r in links}
    assert len(by_key) == len(links) == 46
    if not second:
        assert by_key.keys() <= {r["sig"] for r in reports}
    for n, (r, trace) in enumerate(zip(rows, reports), 1):
        assert trace["n"] == n and trace["sig"] == sha(r["url"])
        assert re.fullmatch("[a-f0-9]{64}", trace["view"])
        length = r["length"]
        shortened = int(not second and isolated(r["matches"], length) != [[0, length]])
        assert trace["cut"] == shortened
        assert sorted(trace["lines"]) == trace["lines"]
        assert all(1 <= v <= r["lines"] for v in trace["lines"])
        details = by_key.get(trace["sig"], {}).get("full" if second else "initial", [])
        assert all(k in trace["lines"] and tag in ("chat", "forum") for k, tag in details)
        trace["hint"] = int(bool(details))
    if not second:
        assert [v["n"] for v in reports[:96] if v["hint"]] == [14, 82, 88]
    return reports


def sheets(second):
    key = ROUNDS[int(second)]
    root = P / "questions"
    results = []
    for file in sorted(root.glob(key + "-*.tsv")):
        if not re.fullmatch(rf"{key}-\d{{4}}\.tsv", file.name):
            continue
        assert file.name == f"{key}-{1 + len(results):04d}.tsv"
        old = len(results)
        for line in file.read_text(encoding="utf8").splitlines():
            pos, grade, place, restricted, at, reason = line.split("\t")
            assert int(pos) == len(results) + 1 and grade in list(CODE)
            assert place in list(ORIGIN) and restricted in ("1", "0")
            if grade == "N":
                assert place == "?" and restricted == "0" and reason == "-" and at == "0"
            else:
                assert int(at) > 0 and reason.endswith(".") and len(reason) > 20
                if grade in "RSP":
                    assert place != "?"
            results.append(
                dict(
                    n=int(pos),
                    grade=grade,
                    channel=place,
                    private=int(restricted),
                    line=int(at),
                    reason=reason,
                )
            )
        assert len(results) > old
    return results


def bind(selected, second=False, partial=False):
    evidence = inventory(selected, second)
    answers = sheets(second)
    assert len(answers) <= len(selected) and (partial or len(answers) == len(selected)), (
        len(answers),
        len(selected),
    )
    result = []
    for t, a, v in zip(selected, answers, evidence):
        assert a["line"] == 0 or a["line"] in v["lines"], a["n"]
        result.append({**t, **a, "cut": v["cut"], "hint": v["hint"]})
    return result


def rated():
    return bind(select(screen()))


def by_channel(rows):
    return dict(
        n=len(rows),
        units=len({row["unit"] for row in rows}),
        projects=len({row["project"] for row in rows}),
        reports=Counter(r["grade"] for r in rows),
        venues=Counter(r["channel"] for r in rows),
        private=sum(r["private"] for r in rows),
        short=sum(r["cut"] for r in rows),
        kinds=Counter(r["kind"] for r in rows),
    )


def compare(a, b):
    byurl = {q["url"]: q for q in b}
    items = []
    for v in a:
        other = byurl.get(v["url"], {})
        fields = ("n", "grade", "channel", "private", "line", "reason", "hint")
        row = {
            k: v[k]
            for k in (
                "source",
                "event",
                "time",
                "unit",
                "project",
                "url",
                "kind",
                "sha",
                "length",
                "lines",
                "cut",
                *fields,
            )
        }
        row.update(hit=int(bool(v["matches"])), **{"again_" + k: other.get(k, "") for k in fields})
        row["both"] = int(v["grade"] in POINT and other.get("grade") in POINT)
        row["either"] = int(v["grade"] in POINT or other.get("grade") in POINT)
        items.append(row)
    return items


def summary(rows, first, repeat, items, source):
    pool = [r for r in rows if r["source"] == source]
    chosen = [r for r in first if r["source"] == source]
    paired = [v for v in items if v["source"] == source and v["again_n"]]

    def joined(test):
        values = [v for v in paired if test(v)]
        return dict(
            **by_channel(values),
            same=sum(v["grade"] == v["again_grade"] for v in values),
            venue=sum(v["channel"] == v["again_channel"] for v in values),
            same_rule=sum((v["grade"] in POINT) == (v["again_grade"] in POINT) for v in values),
            agreement=Counter(v["grade"] + "-" + v["again_grade"] for v in values),
        )

    return dict(
        n=len(pool),
        projects=len({r["project"] for r in pool}),
        units=len({r["unit"] for r in pool}),
        hits=sum(bool(r["matches"]) for r in pool),
        first=by_channel(chosen),
        tag_count=sum(r["hint"] for r in chosen),
        again_tags=sum(r["hint"] for r in repeat if r["source"] == source),
        no_tag=by_channel([r for r in chosen if not r["hint"]]),
        again_no_tag=by_channel([r for r in repeat if r["source"] == source and not r["hint"]]),
        positive=by_channel([r for r in chosen if r["matches"]]),
        negative=by_channel([r for r in chosen if not r["matches"]]),
        again=by_channel([r for r in repeat if r["source"] == source]),
        paired=joined(lambda v: True),
        possible=joined(lambda v: v["either"]),
        same=joined(lambda v: v["both"]),
    )


def main(a):
    rows = screen()
    selected = select(rows)
    inventory(selected)
    print("Screen", Counter((r["source"], bool(r["matches"])) for r in rows))
    if a.inputs:
        return
    first = bind(selected, partial=a.partial and not a.repeat)
    print("First reading", len(first), Counter(v["grade"] for v in first))
    if a.first or (a.partial and not a.repeat):
        return
    second = bind(repeat(first), True, a.partial)
    print("Repeat", len(second), Counter(v["grade"] for v in second))
    if not a.partial:
        entries = compare(first, second)
        result = {key: summary(rows, first, second, entries, key) for key in SOURCES}
        emit(P / "channel-readings.csv", csv_text(entries), a.write)
        emit(P / "channel-summary.json", encode(result), a.write)
        for key in SOURCES:
            print(key, result[key]["same"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for flag in ("inputs", "first", "partial", "repeat", "write"):
        p.add_argument("--" + flag, action="store_true")
    main(p.parse_args())
