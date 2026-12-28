"""Reconcile the portable display sensitivity with both original route ledgers."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict

from threads import check
from verify import records, rows


def digest(r):
    return hashlib.sha256(json.dumps(r, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def indexed(data):
    x = {(r["id"], r["arm"]): r for r in data}
    assert len(x) == len(data)
    return x


def schema(keys, probe):
    hits, extra = set(), set()
    for anchor, body in probe.items():
        lead = keys[anchor]
        assert set(body) == set(lead) | {"added"} and all(body[w] == v for w, v in lead.items())
        assert not set(body["added"]).intersection(lead["hook"])
        hits.update(body["hook"])
        extra.update(body["added"])
    return hits, extra


def session(base, meta):
    assert digest(base) == meta["original"]
    assert not set(map(digest, base)).intersection(map(digest, meta["added"]))
    for r in meta["added"]:
        assert r["route"] in ("search_hook", "read_hook", "explicit") and r["step"] >= 1
    return [{r["key"] for r in records if r["before"]} for records in [base, meta["added"]]]


def audit(stage):
    writer = stage == "ownership"
    notes = indexed(records("ownership-claims"))
    originals = indexed(records("ownership-probes" if writer else "continuity-delivery"))
    checked = indexed(records(stage + "-display"))
    assert originals.keys() == checked.keys()
    if writer:
        assert notes.keys() == checked.keys()
    members = defaultdict(list)
    for r in rows("ownership-fields"):
        if int(r["target"]):
            members[r["id"], r["arm"]].append(r)
    result = defaultdict(Counter)
    cells = {(r["id"], r["arm"], r["field"]): r for r in rows(stage + "-fields")}
    for key, snapshot in checked.items():
        job, arm = key
        original = originals[key]
        notes_now = {r["key"]: r for r in notes[key]["claims"] if r["action"] != "removed"}
        multiline = {m for m, r in notes_now.items() if "\n" in r["reason"]}
        if writer:
            seen, extra = schema(original["probes"], snapshot["probes"])
        else:
            seen, extra = session(original["natural"], snapshot)
        assert (seen | extra) <= notes_now.keys()
        amounts = Counter(
            jobs=1,
            reasons=len(notes_now),
            multiline=len(multiline),
            has_multiline=int(bool(multiline)),
            added_keys=len(extra - seen),
            extra_jobs=int(bool(extra - seen)),
        )
        for row in members[key]:
            field = cells[job, arm, row["field"]]
            current = set(row["current_keys"].split("|")) - {""}
            prior = set(row["obsolete_keys"].split("|")) - {""}
            good = int(row["unopposed"])
            first = int(bool(current & seen) and good)
            new = int(bool(current & (seen | extra)) and good)
            assert first == int(field["got_hook" if writer else "clean"])
            amounts.update(
                n=1,
                original=first,
                augmented=new,
                gained=new - first,
                extra_old=int(bool(prior & extra) and not prior & seen),
            )
            if not writer:
                correct = int(field["correct"])
                assert int(field["seen_and_correct"]) == first * correct
                amounts.update(
                    original_correct=first * correct,
                    augmented_correct=new * correct,
                    added_correct=(new - first) * correct,
                )
        for label in ["all", arm, notes[key]["start"] + "/" + arm]:
            result[label].update(amounts)
    return dict(result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--only", choices=["ownership", "continuity"])
    a = p.parse_args()
    for name in [a.only] if a.only else ["ownership", "continuity"]:
        out = audit(name)
        check(name + "-line-check.json", json.dumps(out, indent=2, sort_keys=True) + "\n", a.write)
        print(name, dict(out["all"]))
