"""Trace both directions of the U disagreements without changing their scores."""

import argparse
import json
from collections import Counter

from available import ratings
from threads import YES, check
from ticket_paths import emit_table
from ticket_splits import LABELS, collection
from unmarked import ARMS, BASE
from verify import rows


def combine(entries, earlier, marked, choices, scope):
    splits = []
    changes = []
    for t in sorted(earlier, key=lambda r: int(r["number"])):
        k = t["id"]
        present = {a: entries[k, a] for a in ARMS if (k, a) in entries}
        row = dict(
            number=t["number"],
            id=k,
            kind=t["class_"],
            point=t["point"],
            comment=t["target_ref"],
            previous=t["note"],
            target=t["check"],
            reference=t["check_reason"],
        )
        for a in ("archive", "summary", "source"):
            row["j_" + a] = t[a]
            row["m_" + a] = marked[k, a]["resolved"] if (k, a) in marked else None
        for a in ARMS:
            s = present.get(a)
            c = choices.get((k, a))
            if s:
                assert (s["choice"] != "") == bool(c)
                assert not c or s["session_hash"] == c["session"]
                extent = scope[k, s["reuse"] or a]
            else:
                extent = None
                assert c is None
            for name in (
                "resolved",
                "status",
                "choice",
                "selector",
                "pre_target",
                "pre_discussion",
                "pre_handoff",
                "patch",
                "double",
                "disagree",
                "choice_unclear",
                "unclear",
            ):
                row[a + "_" + name] = s.get(name) if s else None
            for name in (
                "submitted",
                "files",
                "matched",
                "added",
                "removed",
                "problem_checks",
                "repeat_checks",
            ):
                row[a + "_" + name] = extent[name] if extent else None
            for name in ("ordinary", "handoff", "only", "revised_only"):
                row[a + "_" + name] = c[name] if c and c["timing"] == "1" else None
        for plus, minus in BASE.items():
            if not (plus in present and minus in present):
                continue
            a, b = present[plus], present[minus]
            if a["reuse"]:
                assert (
                    a["reuse"] == minus
                    and a["resolved"] == b["resolved"]
                    and a["patch"] == b["patch"]
                )
            info = dict(row, note_arm=plus, other=minus)
            if a["choice"] != b["choice"]:
                assert a["choice"] and b["choice"]
                changes.append(
                    dict(
                        info,
                        choice_winner=plus if int(a["choice"]) else minus,
                        same_grade=int(a["resolved"] == b["resolved"]),
                    )
                )
            if a["resolved"] != b["resolved"]:
                splits.append(dict(info, winner=plus if int(a["resolved"]) else minus))
    return splits, changes


def gather():
    def read(name):
        return {(s["id"], s["arm"]): s for s in rows(name)}

    sessions = read("unmarked-sessions")
    opportunities = read("comment-choices") if any(r["choice"] for r in sessions.values()) else {}
    return combine(
        sessions,
        rows("thread-effects"),
        read("tickets-sessions"),
        opportunities,
        collection("unmarked"),
    )


def classify(splits, labels):
    counts = Counter()
    assert len(splits) == len(labels)
    for s, r in zip(splits, labels):
        assert all(s[k] == r[k] for k in ("number", "note_arm", "winner"))
        kind = r["type"]
        assert kind in LABELS
        plus = s["winner"] == s["note_arm"]
        loser = s["other"] if plus else s["note_arm"]
        if s[loser + "_submitted"] in ("invalid", "empty"):
            assert kind == "Format"
        elif s["kind"] not in YES:
            assert kind == "None"
        else:
            assert kind not in ("Format", "None")
        s["type"] = kind
        for key, low in (("evidence", 50), ("alternative", 20)):
            assert len(r[key]) > low
            s[key] = r[key]
        counts[s["note_arm"] + ("/gain/" if plus else "/loss/") + kind] += 1
    return counts


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--inspect", action="store_true")
    opts = p.parse_args()
    splits, changed = gather()
    if opts.inspect:
        for s in splits:
            print(s["number"], s["id"], s["note_arm"], s["winner"], s["kind"], s["target"])
        print("Changed choices", [(c["number"], c["choice_winner"]) for c in changed])
        return
    counts = classify(splits, ratings("comment-splits"))
    if splits:
        emit_table("comment-splits", splits, opts.write)
    if changed:
        emit_table("comment-changed", changed, opts.write)
    info = dict(
        issues=len({j["id"] for j in splits}),
        contrasts=len(splits),
        counts=counts,
        changed=len(changed),
        unchanged_grade=sum(r["same_grade"] for r in changed),
        changed_ids=sorted(set(r["id"] for r in changed)),
    )
    check("comment-splits.json", json.dumps(info, sort_keys=True, indent=2) + "\n", opts.write)
    print(info)


if __name__ == "__main__":
    main()
