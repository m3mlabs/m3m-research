"""Accept a single alternative wire unit on all probes, preserving every primary result."""

import argparse
import json
import re
from collections import Counter, defaultdict
from itertools import combinations

from converter_mistakes import PANELS, eq, mapping
from ratification import digest, rounded
from threads import check
from ticket_paths import emit_table
from verify import PAPER, infer, load, records, rows

RUNS = ["contracts", "handoff", "joined", "inline", "continuity", "merge"]
KEY = load("behavior-key")
CASE = {r["id"]: r for r in load("schedule")["assignments"]}


def records_and_keys(label):
    if label in RUNS:
        prefix = "" if label == "contracts" else label + "-"
        raw = records(prefix + "observations")
        sessions = {(r["id"], r["arm"]): r for r in rows(prefix + "sessions")}
        assert len(raw) == len(sessions)
        for r in raw:
            c = CASE[r["id"]]
            s = sessions[c["id"], r["arm"]]
            assert c["domain"] == s["domain"]
            values = KEY["records"][c["id"]]
            truth = []
            for x in values:
                expected = {}
                for f, bit in zip(KEY["fields"][c["domain"]], c["bits"]):
                    expected[f["key"]] = mapping(f["rules"][bit])[1](x[f["source"]])
                truth.append(expected)
            yield s, values, truth, r["observations"]
    else:
        name = PANELS[label][0]
        tests = {t["id"]: t for t in records(name + "-checks")}
        if name == "receipts":
            raw = records("receipts-evidence-1")
            if (PAPER / "receipts-evidence-2.jsonl").exists():
                raw += records("receipts-evidence-2")
        else:
            raw = records(label + "-evidence")
        sessions = rows(label + "-sessions")
        assert len(raw) == len(sessions)
        for r, s in zip(raw, sessions):
            assert s["receipt"] == r["receipt"]
            t = tests[r["id"]]
            late = label == "supersession" and not s["arm"].startswith("sep_")
            truth = t["after" if late else "original"]
            obs = r["observations"] if s["form"] == "1" else []
            if obs:
                assert digest(obs) == r["original_hash"] == r["repeat_hash"]
            yield s, t["inputs"], truth, obs


def regrade(label, s, inputs, truth, obs):
    (f,) = [x for x in KEY["fields"][s["domain"]] if x["rules"][0].startswith("send ")]
    size = int(re.search(r"blocks of (\d+) input units", f["rules"][0])[1])
    field = f["key"]
    block = field in truth[0]
    assert len(inputs) == len(truth) == (8 if label in RUNS else 72)
    assert all(set(x) == set(truth[0]) for x in truth)
    if block:
        assert any(row[field] != 0 for row in truth)
    valid = bool(
        obs
        and len(obs) == len(truth)
        and all(
            r.get("exact") and not r["mutation"] and set(r["wire"]) == set(truth[0]) for r in obs
        )
    )
    other = valid and all(
        eq(item["wire"][key], target[key])
        for item, target in zip(obs, truth)
        for key in target
        if key != field
    )

    def matches(multiplier):
        return (
            block
            and valid
            and all(eq(r["wire"][field], t[field] * multiplier) for r, t in zip(obs, truth))
        )

    right, scaled = matches(1), matches(size)
    assert not (right and scaled)
    strict = other and (not block or right)
    assert strict == bool(int(s["resolved"])), (label, s["id"], s["arm"])
    return dict(
        id=s["id"],
        domain=s["domain"],
        arm=s["arm"],
        probes=len(inputs),
        includes_block=int(block),
        size=size if block else "",
        other_correct=int(other),
        counted=int(right),
        scaled=int(scaled),
        strict=int(strict),
        alternative=int(other and scaled),
        either=int(strict or (other and scaled)),
    )


def comparisons(result):
    groups = defaultdict(dict)
    for r in result:
        groups[r["arm"]][r["id"]] = r
    arms = {}
    for key, units in groups.items():
        counts = Counter()
        for r in units.values():
            counts.update(
                {
                    k: r[k]
                    for k in (
                        "includes_block",
                        "counted",
                        "scaled",
                        "strict",
                        "alternative",
                        "either",
                    )
                }
            )
        assert counts["strict"] + counts["alternative"] == counts["either"]
        arms[key] = dict(n=len(units), **counts)
    estimates = {}
    for a, b in combinations(sorted(groups), 2):
        ids = sorted(groups[a].keys() & groups[b].keys())
        if len(ids) >= 2:
            estimates[a + "/" + b] = {
                k: infer([groups[b][i][k] - groups[a][i][k] for i in ids], 0.05)
                for k in ("strict", "either")
            }
    return dict(arms=arms, paired=estimates)


def run(label, write):
    entries = [regrade(label, *v) for v in records_and_keys(label)]
    r = comparisons(entries)
    stem = label + "-wire"
    emit_table(stem, entries, write)
    out = rounded(r)
    check(stem + ".json", json.dumps(out, indent=2, sort_keys=True) + "\n", write)
    print(label, {k: (x["strict"], x["alternative"], x["scaled"]) for k, x in r["arms"].items()})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--only", choices=RUNS + list(PANELS), nargs="+")
    args = p.parse_args()
    for label in args.only or RUNS + list(PANELS):
        run(label, args.write)
