"""Check every ordinary file submitted by a K writer and combine its coverage with lookup."""

import argparse
import csv
import hashlib
import io
import json
import random
import re
import statistics

from threads import check, read, rows
from writers import ARMS, FRAME, index, interpret, key, load, schedule

NAMES = """Ashford Beacon Cedar Dovetail Eastmere Fenland Glenwood Haddock
Isla Jasper Kildare Lindale Mersey Northwell Oakley Plover Quarry Redleaf
Selby Teal Underhill Vale Willow Yarrow Zephyr Alder Bracken Clay Devon Ealing
Fairway Garnet Hoxton Inkstone Jensen Kite Limewood Medlar Norwood Orchid
Picket Reed Seaford Trellis Union Venture Wren York Amber Basil Craven Dot
Ember Field Granite Hazel Ivy Juniper Kingston Larch Meadow Nutmeg Otter
Pearl River Summit Truro Uptown Verity Wharf Yard Zenith""".split()
REQUIRED = {"delivery/intake.py", "tests/test_intake.py"}


def sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def ticket(seed, ai, j):
    r = random.Random(seed * 817 + ai * 101 + j * 3 + 1)
    return f"F{r.randrange(2000, 9999)}-{ai * 6 + j + 10}"


def validate(card, f, history, fields):
    assert f["state"] == "created" and card["sites"] == [dict(path=f["path"], whole=True)]
    assert re.fullmatch(r"(docs|worklog/[a-z]+/2026-(10|12))/[\w-]+\.(txt|md)", f["path"], re.ASCII)
    assert sha(card["reason"]) == f["blob"] == card["key"]
    seed = history["seed"]
    rng = random.Random(seed + 110921)
    names, codes = rng.sample(NAMES, 62), rng.sample(range(10000, 99000), 31)
    ai = rng.randrange(31)
    assert card["account"] == [names[ai], names[ai + 31], f"SA-{codes[ai]}"]
    assert history["domain"] == card["domain"] and len(card["fields"]) == 6
    mask = ""
    for j, ref in enumerate(card["fields"]):
        truth = fields[card["domain"]][j]
        assert ref["source"] == truth["source"] and ref["output"] == truth["key"]
        bit = history["bits"][j]
        assert ref["rule"] == truth["rules"][bit]
        assert ref["outdated"] == (truth["rules"][1 - bit] if j in history["changed"] else "")
        assert ref["ref"] == ticket(seed, ai, j)
        mask += str(int(ref["ref"] in card["reason"]))
    assert mask == f["tickets"]


def material():
    marks = interpret("filing")
    docs = {r["key"]: r for r in rows("filing-cards")}
    assert list(docs) == sorted(docs, key=sha) and docs.keys() == marks.keys()
    proof = {r["key"]: r for r in read("filing-recovery")}
    assert len(proof) == len(read("filing-recovery")) == 87 and proof.keys() == docs.keys()
    jobs = index(read("ownership-jobs"))
    probes = index(rows("ownership-probes"))
    assert list(probes) == list(jobs) == schedule()
    fields = load("behavior-key")["fields"]
    found = set()
    groups = {}
    for k, row in probes.items():
        items = {}
        for f in row["files"]:
            if f["path"] in REQUIRED:
                continue
            h = f["blob"]
            assert h not in found and f["path"] not in items
            found.add(h)
            p = proof[h]
            assert (p["id"], p["arm"], p["path"]) == (k[0], k[2], f["path"])
            assert p["writer"] == jobs[k]["session_hash"]
            validate(docs[h], f, FRAME[k[0]], fields)
            items[f["path"]] = docs[h]
        assert len(items) == int(jobs[k]["extra_files"])
        groups[k] = items
    assert found == docs.keys()
    return groups, marks


def coverage():
    files, marks = material()
    ledger = []
    seen = set()
    for row in read("ownership-fields"):
        k = key(row)
        j = int(row["field"])
        assert j in range(6) and (k, j) not in seen
        seen.add((k, j))
        values = {marks[f["key"]][j] for f in files[k].values()}
        bad = bool(values & set("OX"))
        opposed = row["obsolete"] == "1" or row["invalid"] == "1"
        paper = int("C" in values and not bad)
        mem = int(row["got_lookup"])
        assert not (mem and opposed)
        ledger.append(
            dict(
                id=k[0],
                start=k[1],
                arm=k[2],
                field=j,
                target=int(row["target"]),
                expired=int(row["expired"]),
                files=len(files[k]),
                file=paper,
                lookup=mem,
                file_only=paper * (1 - mem),
                lookup_only=mem * (1 - paper),
                both=paper * mem,
                neither=(1 - mem) * (1 - paper),
                document_problem=int(bad),
                store_problem=int(opposed),
                union=int((paper or mem) and not bad and not opposed),
            )
        )
    assert len(seen) == 192 * 6
    return ledger


def summarize(group):
    jobs = sorted({r["id"] for r in group})
    stats = dict(
        jobs=len(jobs), fields=len(group), with_files=len({r["id"] for r in group if r["files"]})
    )
    for k in (
        "file",
        "lookup",
        "file_only",
        "lookup_only",
        "both",
        "neither",
        "union",
        "store_problem",
        "document_problem",
    ):
        stats[k] = sum(r[k] for r in group)
        if k in ("file", "lookup", "union"):
            rates = [statistics.mean(r[k] for r in group if r["id"] == job) for job in jobs]
            stats[k + "_complete"] = rates.count(1)
            stats[k + "_mean"] = statistics.mean(rates)
    return stats


def main(write):
    table = coverage()
    out = io.StringIO()
    c = csv.DictWriter(out, list(table[0]), lineterminator="\n")
    c.writeheader()
    c.writerows(table)
    check("filing-coverage.csv", out.getvalue(), write)
    groups = {}
    for arm in ARMS:
        by = groups[arm] = {}
        for start in ("all", "capture", "upkeep"):
            g = [x for x in table if x["arm"] == arm and start in ("all", x["start"])]
            by[start] = {
                k: summarize([x for x in g if k == "all" or x[k]])
                for k in ("target", "expired", "all")
            }
        print(arm, by["all"]["target"])
    check("filing-results.json", json.dumps(groups, sort_keys=True, indent=2) + "\n", write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
