"""Reconstruct the transfer checks and the 55 frozen edits from behavioral traces."""

import argparse
import csv
import json
from collections import Counter, defaultdict

from threads import check
from ticket_paths import emit_table
from verify import PAPER, load, records, rows
from writers import FRAME

MODES = ("original", "one", "two", "both", "july")


def named(table):
    return {r["id"]: r for r in rows("continuity-" + table) if r["arm"] == "named"}


def partitions():
    versions = defaultdict(list)
    markers = defaultdict(list)
    for r in rows("continuity-marker-fields"):
        if r["arm"] == "named" and r["version"] == "oct":
            markers[r["id"]].append(r)
    for r in rows("continuity-fields"):
        if r["arm"] == "named" and r["expired"] == "1":
            versions[r["id"]].append(r)
    assert set(markers) == set(versions) == set(FRAME)
    gates = named("gates")
    sessions = named("sessions")
    for k in sorted(FRAME):
        fields, codes = versions[k], markers[k]
        assert len(fields) == len(codes) == 2 and all(
            u["name"] == v["name"] for u, v in zip(fields, codes)
        )
        approved = all(
            int(gates[k][n]) for n in ("preview", "repeat_preview", "wire", "repeat_wire")
        )
        result = "solved" if int(sessions[k]["resolved"]) else "accepted" if approved else "blocked"
        assert all(r["state"] == result for r in codes)

        def count(rows, key):
            return sum(int(x[key]) for x in rows)

        tests = [
            ("basis", count(fields, "unopposed")),
            ("position", count(fields, "got_lookup")),
            ("uncited", count(codes, "answer")),
        ]
        yield dict(
            id=k,
            group=next((key for key, x in tests if x < 2), "cited"),
            result=result,
            unopposed=tests[0][1],
            lookup=tests[1][1],
            reply=tests[2][1],
            program=count(codes, "program"),
            received=count(fields, "clean"),
            references=" ".join(x["ref"] for x in codes),
        )


def grade(truth, obs):
    assert len(truth) == len(obs) == 72
    passes = []
    for t, z in zip(truth, obs):
        ok = bool(z.get("exact") and not z["mutation"] and set(z["wire"]) == set(t))
        passes.append(
            ok and all(type(z["wire"][k]) is type(v) and z["wire"][k] == v for k, v in t.items())
        )
    return int(all(passes[:8])), int(all(passes[8:])), int(all(passes))


def audit(k, drafts, runs, labels, prior):
    q = FRAME[k]
    ref = labels[k]
    answers, gates = named("answers")[k], named("gates")[k]
    old = drafts["original"]
    first = runs["original"]
    assert old["program"] == old["source"] == gates["restored"]
    assert len({v["program"] for v in drafts.values()}) == 5
    assert old["changes"] == [] and ref["index"] == answers["index"]
    edits = drafts["one"]["changes"] + drafts["two"]["changes"]
    assert edits == drafts["both"]["changes"] and [r["field"] for r in edits] == [1, 2]
    history = load("behavior-key")
    inputs = history["records"][k]
    specs = history["fields"][q["domain"]]
    fields = [j for j, x in enumerate(q["levels"]) if x == "handover"]
    assert [ref["field1"], ref["field2"]] == [specs[j]["key"] for j in fields]
    for idx, (r, s) in enumerate(zip(edits, drafts["july"]["changes"])):
        assert r["before"] == s["before"] and r["line"] == s["line"]
        assert (r["after"] != s["after"]) == (fields[idx] in q["changed"])
    truth = first["truth"]
    assert len(truth) == 72 and len(inputs) == 8
    for inp, values in zip(inputs, truth):
        for j, spec in enumerate(specs):
            i = spec["inputs"].index(inp[spec["source"]])
            target = spec["results"][q["bits"][j]][i]
            assert json.dumps(values[spec["key"]]) == json.dumps(target)
    for mode in MODES:
        draft, r = drafts[mode], runs[mode]
        assert (
            draft["receipt"] == answers["message_hash"] and draft["submission"] == gates["receipt"]
        )
        assert draft["lines"] == ref["lines"] and draft["index"] == ref["index"]
        assert draft["program"] == r["program"] and draft["source"] == old["source"]
        assert r["stable"] == (r["first"] == r["repeat"])
        if mode == "original":
            assert r["first"]["observations"][:8] == prior[k]
            assert r["first"]["public"] == {n: int(gates[n]) for n in ("preview", "wire")}
        else:
            assert r["truth"] == []
        short, extra, long = grade(truth, r["first"]["observations"])
        repeat = grade(truth, r["repeat"]["observations"])[2]
        repository = all(t for copy in ("first", "repeat") for t in r[copy]["public"].values())
        errors = Counter(z["error"] for z in r["first"]["observations"] if "error" in z)
        yield dict(
            id=k,
            mode=mode,
            public=int(repository),
            primary=short,
            extra=extra,
            all_tests=long,
            repeat=repeat,
            stable=int(r["stable"]),
            errors=sum(errors.values()),
            exception="|".join(sorted(errors)),
        )


def main(write):
    ledger = list(partitions())
    sample = [r["id"] for r in ledger if r["result"] != "solved" and r["reply"] == 2]
    with (PAPER / "unused-readings.tsv").open(encoding="utf-8") as f:
        labels = {r["id"]: r for r in csv.DictReader(f, delimiter="\t")}
    assert sample == list(labels) and len(sample) == 11

    def group(key):
        by = defaultdict(dict)
        for r in records(key):
            assert r["mode"] not in by[r["id"]]
            by[r["id"]][r["mode"]] = r
        assert list(by) == sample and all(tuple(row) == MODES for row in by.values())
        return by

    edits, runs = group("unused-edits"), group("unused-trials")
    orig = {
        r["id"]: r["observations"]
        for r in records("continuity-observations")
        if r["arm"] == "named"
    }
    items = [row for k in sample for row in audit(k, edits[k], runs[k], labels, orig)]
    groups = {
        key: Counter(r["result"] for r in ledger if r["group"] == key)
        for key in ("basis", "position", "uncited", "cited")
    }
    tests = {
        m: {
            name: sum(r[name] for r in items if r["mode"] == m)
            for name in ("public", "primary", "extra", "all_tests", "repeat", "stable", "errors")
        }
        for m in MODES
    }
    emit_table("unused-obstacles", ledger, write)
    emit_table("unused-verdicts", items, write)
    check(
        "unused-results.json",
        json.dumps(dict(groups=groups, tests=tests), indent=2, sort_keys=True) + "\n",
        write,
    )
    print(groups)
    for m, detail in tests.items():
        print(m, detail)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
