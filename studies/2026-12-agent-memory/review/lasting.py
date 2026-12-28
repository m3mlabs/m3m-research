"""Keep the source and claim stable across all dated appearances of the same change."""

import argparse
import json
from collections import Counter, defaultdict

if __package__:
    from .cited_claims import count, interpretable, marks, ordered
    from .verify import records, rows
else:
    from cited_claims import count, interpretable, marks, ordered
    from verify import records, rows

TABLES = ("citation", "reserve", "advance")
PREFIX = {"earlier": "origin", "later": "fate"}


def frame():
    old = {r["later"]: r for r in interpretable()[0]}
    all_pairs = []
    unique = {}
    fixed = {}
    for label in TABLES:
        batch = rows(label + "-readings")
        inputs = records(label + "-inputs")
        assert len(batch) == len(inputs)
        for d, r in zip(batch, inputs):
            assert r["later"] == d["later"] and r["earlier"] == d["earlier"]
            if d["category"] not in "FCKB":
                continue
            t = d["earlier"]
            src = {k: r[k] for k in ["project", "earlier", "old_body", "old_date", "old_pos"]}
            assert unique.setdefault(t, src) == src
            base = {
                k: r[k] for k in ["index", "later", "earlier", "project", "old_body", "new_body"]
            }
            record = dict(batch=label, grade=d["grade"], **base)
            if label == "citation":
                match = old.pop(r["later"])
                assert all(k not in match or match[k] == v for k, v in record.items())
                record.update(match)
                answer = {k: v for k, v in match.items() if k.startswith("origin")}
                assert fixed.setdefault(t, answer) == answer
            all_pairs.append(record)
    assert not old and len(unique) == 1018 and len(all_pairs) == 1170
    assert len({v["later"] for v in all_pairs}) == 1170
    new = ordered([s for k, s in unique.items() if k not in fixed], "origin", "earlier")
    assert len(new) == 597 and len(fixed) == 421
    return all_pairs, fixed, new


def decisions():
    pairs, previous, wanted = frame()
    answers = marks("statement", "RGEU", len(wanted))
    for sample, answer in zip(wanted, answers):
        v = {k.replace("statement", "origin"): s for k, s in answer.items()}
        v["origin"] += 421
        previous[sample["earlier"]] = v
    labelled = []
    for p in pairs:
        row = dict(p, **previous[p["earlier"]])
        labelled.append(row)
    assigned = ordered(
        [p for p in labelled if p["batch"] != "citation" and p["origin_code"] in "RG"],
        "fate",
        "later",
    )
    return labelled, assigned


def complete():
    all_pairs, wanted = decisions()
    offset = max(t["fate"] for t in all_pairs if t["batch"] == "citation")
    answers = marks("returning", "SQLU", len(wanted))
    index = {}
    for sample, answer in zip(wanted, answers):
        v = {k.replace("returning", "fate"): s for k, s in answer.items()}
        v["fate"] += offset
        index[sample["later"]] = v
    default = dict(fate=0, fate_line=0, fate_code="-", fate_note="")
    for p in all_pairs:
        if p["batch"] != "citation":
            p.update(index.pop(p["later"], default))
        assert (p["fate_code"] != "-") == (p["origin_code"] in "RG")
        assert p["origin_code"] in "RGEU" and p["fate_code"] in "-SQLU"
    assert not index
    return all_pairs


def chains(data):
    by_id = {r["later"]: r for r in data}
    uses = defaultdict(list)
    for r in data:
        uses[r["earlier"]].append(r)
    middle = sorted(uses.keys() & by_id.keys())
    per_source = Counter(len(p) for p in uses.values())
    steps = Counter()

    def depth(x):
        d = 0
        while x in by_id:
            x = by_id[x]["earlier"]
            d += 1
            assert d <= len(data)
        return d

    for r in data:
        steps[depth(r["later"])] += 1
    roles = Counter()
    for x in middle:
        for event in uses[x]:
            assert event["project"] == by_id[x]["project"]
            roles[by_id[x]["fate_code"] + event["fate_code"]] += 1
    return dict(
        sources=len(uses),
        multiplicity=per_source,
        steps=steps,
        middle=middle,
        roles=roles,
        both=sum({r["fate_code"] for r in group} >= {"S", "Q"} for group in uses.values()),
    )


def report(data):
    out = {}
    for label in (*TABLES, "early", "all"):
        pool = [
            r
            for r in data
            if label == r["batch"]
            or label == "all"
            or (label == "early" and r["batch"] != "advance")
        ]
        out[label] = {}
        for name, letters in (
            ("engineering", "FCK"),
            ("reversals", "B"),
            ("repair", "F"),
            ("revision", "C"),
            ("precedent", "K"),
        ):
            p = [r for r in pool if r["grade"][0] in letters]

            def tally(q):
                return {k: v for k, v in count(q).items() if k != "cases"}

            out[label][name] = dict(
                full=tally(p), omit=tally([r for r in p if r["project"] != "django/django"])
            )
    out["chains"] = chains(data)
    out["engineering_chains"] = chains([r for r in data if r["grade"][0] in "FCK"])
    return out


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--first", action="store_true")
    a = p.parse_args()
    if a.first:
        print("New statements", len(frame()[2]))
    else:
        data = complete()
        table = report(data)
        emit_table("lasting", data, a.write)
        check("lasting.json", json.dumps(table, sort_keys=True, indent=2) + "\n", a.write)
        print("Engineering", [table[n]["engineering"]["full"]["fates"] for n in TABLES])
