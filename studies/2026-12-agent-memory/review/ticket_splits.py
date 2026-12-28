"""Check every primary M split against its two grades and the older discussion study."""

import argparse
import json
from collections import Counter
from pathlib import PurePosixPath

from available import ARMS, ratings
from test_evidence import SHA, assess
from threads import YES, check
from ticket_paths import emit_table
from verify import records, rows

LABELS = ("Format", "None", "Different", "Shared", "Separate", "Open")


def affected(test, identifiers):
    """Earlier failures still unresolved or once-passing checks that ceased to pass."""
    before = next(
        x["before"]
        for x in test["calibration"]
        if assess(test["roles"], x["before"], x["after"])["resolved"]
    )
    (entry,) = [
        r for r in test["submissions"] if (r["patch"], r["first"], r["second"]) == identifiers
    ]
    output = []
    for trial in entry["trials"]:
        bad = []
        if not trial.get("error"):
            states = zip(test["names"], test["roles"], before["states"], trial["states"])
            for k, role, was, now in states:
                if (role in "TR" or was == "p") and now != "p":
                    bad.append(k)
        output.append(sorted(bad))
    return output


def measurements(obj, target):
    if not obj:
        return dict(files=0, matched=0, added=0, removed=0)
    assert SHA.fullmatch(obj["patch"]) and SHA.fullmatch(obj["diff"])
    files = obj["files"]
    assert files and len({entry["path"] for entry in files}) == len(files)
    for x in files:
        p = PurePosixPath(x["path"])
        assert not p.is_absolute() and ".." not in p.parts and p.suffix == ".py"
        assert SHA.fullmatch(x["old"]) and SHA.fullmatch(x["new"])
        assert all(x[name] >= 0 for name in ("before", "after", "plus", "minus", "hunks"))
        assert x["before"] + x["plus"] == x["after"] + x["minus"]
        assert x["before"] >= x["minus"] and x["after"] >= x["plus"]
        assert bool(x["hunks"]) == bool(x["plus"] + x["minus"]) == (x["old"] != x["new"])
    return dict(
        files=len(files),
        matched=sum(f["path"] in target for f in files),
        added=sum(f["plus"] for f in files),
        removed=sum(f["minus"] for f in files),
    )


def collection(stem="ticket"):
    source = {"ticket": "test-evidence", "unmarked": "unmarked-evidence"}[stem]
    tests = {r["id"]: r for r in records(source)}
    reference = {r["id"]: r["files"] for r in records("after-frame")}
    scope = records(stem + "-scopes")
    scopes = {(v["id"], v["patch"]): v for v in scope}
    assert len(scope) == len(scopes)
    summary = {}
    seen = set()
    for r in rows(stem + "-repairs"):
        k, sig = r["id"], r["patch"]
        detail = summary[k, r["arm"]] = dict(id=k, arm=r["arm"], submitted=r["submission"])
        payload = scopes[k, sig] if sig else None
        info = measurements(payload, reference[k])
        assert int(r["file_count"]) == info["files"]
        detail.update(**info)
        if sig:
            affected_ids = affected(tests[k], (sig, r["test1"], r["test2"]))
            assert affected_ids == payload["affected"]
            seen.add((k, sig))
            for trial, n in zip(affected_ids, ("resolved", "second")):
                if int(r[n]):
                    assert not trial
            detail.update(problem_checks=len(affected_ids[0]), repeat_checks=len(affected_ids[1]))
        else:
            detail.update(problem_checks=None, repeat_checks=None)
    assert seen == scopes.keys()
    return summary


def discordant(summaries):
    participants = {(r["id"], r["arm"]): r for r in rows("tickets-sessions")}
    choices = {(r["id"], r["arm"]): r for r in rows("available-evidence")}
    earlier = {r["id"]: r for r in rows("thread-effects")}
    splits = []
    for k, t in sorted(earlier.items(), key=lambda item: int(item[1]["number"])):
        if not all((k, a) in participants for a in ("archive", "summary")):
            continue
        base, linked = [participants[k, a] for a in ("archive", "summary")]
        if base["resolved"] == linked["resolved"]:
            continue
        winner = "summary" if linked["resolved"] == "1" else "archive"
        row = dict(
            id=k,
            number=t["number"],
            winner=winner,
            kind=t["class_"],
            point=t["point"],
            comment=t["target_ref"],
            previous=t["note"],
            target=t["check"],
            reference=t["check_reason"],
        )
        for a in ARMS:
            s = participants.get((k, a))
            c = choices.get((k, a))
            row["j_" + a] = t[a]
            fields = (
                "resolved",
                "status",
                "choice",
                "selector",
                "pre_target",
                "pre_discussion",
                "pre_handoff",
                "patch",
                "double",
                "unclear",
            )
            for name in fields:
                row[a + "_" + name] = s.get(name) if s else None
            scope = summaries[k, s["reuse"] or a] if s else None
            for name in (
                "submitted",
                "files",
                "matched",
                "added",
                "removed",
                "problem_checks",
                "repeat_checks",
            ):
                row[a + "_" + name] = scope[name] if scope else None
            for name in ("ordinary", "handoff", "only", "revised_only"):
                row[a + "_" + name] = c[name] if c and c["timing"] == "1" else None
        splits.append(row)
    return splits


def annotate(splits):
    entries = ratings("ticket-judgments")
    assert len(entries) == len(splits)
    tab = Counter()
    for r, t in zip(splits, entries):
        assert r["number"] == t["number"] and r["winner"] == t["winner"]
        kind = t["type"]
        assert kind in LABELS
        lost = "archive" if t["winner"] == "summary" else "summary"
        if r[lost + "_submitted"] in ("invalid", "empty"):
            assert kind == "Format"
        elif r["kind"] not in YES:
            assert kind == "None"
        else:
            assert kind not in {"None", "Format"}
        assert len(t["evidence"]) > 50 and len(t["alternative"]) > 20
        r.update(type=kind, evidence=t["evidence"], alternative=t["alternative"])
        tab[r["winner"] + "/" + kind] += 1
    return tab


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--inspect", action="store_true")
    parser.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    summaries = collection()
    splits = discordant(summaries)
    if opts.inspect:
        for s in splits:
            print(s["number"], s["id"], s["winner"], s["kind"], s["target"], s["previous"])
        return
    labels = annotate(splits)
    if splits:
        emit_table("ticket-splits", splits, opts.write)
    check(
        "ticket-explanations.json",
        json.dumps(dict(n=len(splits), labels=labels), indent=2, sort_keys=True) + "\n",
        opts.write,
    )
    print(len(splits), "primary disagreements", labels)


if __name__ == "__main__":
    main()
