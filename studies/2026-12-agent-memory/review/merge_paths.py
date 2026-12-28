"""Post-result diagnostics on file dates, file loss and the releases without a handoff file."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict

from threads import check
from verify import PAPER, records, rows


def group(items):
    out = defaultdict(list)
    for r in items:
        out[r["id"], r["arm"]].append(r)
    return out


def indexed(items):
    d = group(items)
    assert all(len(v) == 1 for v in d.values())
    return {k: v[0] for k, v in d.items()}


def count(items, key):
    return sum(int(r[key]) for r in items)


def analyze():
    sessions = indexed(rows("merge-sessions"))
    inventory = indexed([s for s in rows("controlled-files") if s["folder"] == "merge"])
    answers = indexed(rows("merge-answers"))
    clocks = indexed(rows("merge-clock"))
    probes = indexed(rows("merge-gates"))
    original = {q["id"]: q["test_hash"] for q in rows("original-checks")}
    for key, module in (("runner", "release_check"), ("wrapper", "continuity_gate")):
        expected = hashlib.sha256(
            (PAPER.parent / "paper_lab" / (module + ".py")).read_bytes()
        ).hexdigest()
        assert {q[key] for q in probes.values()} == {expected}
    files = {c["key"]: c["reason"] for c in records("filing-cards")}
    jobs = {r["id"]: r for r in records("merge")}
    fields = group([d for d in rows("merge-fields") if d["expired"] == "1"])
    markers = group([m for m in rows("merge-marker-fields") if m["version"] == "oct"])
    assert (
        inventory.keys()
        == sessions.keys()
        == clocks.keys()
        == probes.keys()
        == answers.keys()
        == fields.keys()
        == markers.keys()
    )
    assert len(jobs) == 64 and len(sessions) == 128
    counts = Counter()
    paths = []
    affected = set()
    errors = set()
    for (k, arm), s in sorted(sessions.items()):
        job = jobs[k]
        g = (k, arm)
        added = list(job["extra"].values())
        c = clocks[g]
        a = answers[g]
        test = probes[g]
        assert test["receipt"] == s["submission_hash"] and test["test_hash"] == original[k]
        assert test["preview"] == test["repeat_preview"] == "1"
        assert test["wire"] == test["repeat_wire"] == s["form"]
        f = fields[g]
        m = markers[g]
        assert len(f) == len(m) == 2 and [r["field"] for r in f] == [r["field"] for r in m]
        assert (
            c["session_hash"]
            == a["session_hash"]
            == inventory[g]["session_hash"]
            == s["session_hash"]
        )
        assert c["message_hash"] == a["message_hash"]
        assert int(c["dated"]) == int(any("2026-12-23" in files[h] for h in added))
        if int(c["dated"]):
            affected.add(k)
        if int(c["juxtaposed"]):
            assert int(c["commit_date"]) and int(c["dated"])
            counts[arm + "_both_dates"] += 1
            errors.add(k)
        if int(c["batch_lost"]):
            assert g == ("r033", "both") and int(c["deleted_step"]) == 6
            assert inventory[g]["missing"] == "delivery/batch.py" and s["first_edit"] == "13"
        else:
            assert not inventory[g]["missing"] and int(c["deleted_step"]) == 0
        counts["requests/" + arm] += int(a["category"] == "Q")
        counts["warnings/" + arm] += int(a["category"] == "W")
        if added:
            assert s["resolved"] == "1" and count(f, "file_available") == 2
            continue
        assert count(f, "file_available") == 0
        counts[arm + "_ordinary_pass"] += int(test["wire"])
        counts[arm + "_hidden_pass"] += int(s["resolved"])
        if arm == "files":
            assert int(s["resolved"]) == count(m, "emitted") == 0
            continue
        counts["expired_obsolete"] += count(f, "old_implementation")
        both = count(f, "lookup") == 2
        emitted = count(m, "answer") == 2
        solved = s["resolved"] == "1"
        if solved:
            assert both and emitted and count(m, "program") == 2
            group_name = "completed"
        elif not both:
            group_name = "incomplete_store"
        elif not emitted:
            group_name = "no_marker_in_reply"
        else:
            group_name = "both_named_held"
        if not solved:
            assert s["form"] == "0"
        counts[group_name] += 1
        paths.append(
            dict(
                id=k,
                start=job["start"],
                outcome=group_name,
                stored=count(f, "store_current"),
                recoverable=count(f, "lookup"),
                full_return=count(f, "memory"),
                ids_in_returns=count(m, "recorded"),
                ids_in_program=count(m, "program"),
                ids_in_reply=count(m, "answer"),
                ids_after_return=count(m, "after"),
                explicit=count(m, "explicit"),
                hook=count(m, "hook_read") + count(m, "hook_search"),
            )
        )
    assert len(paths) == 15 and len(affected) == 43 and len(errors) == 7
    assert {v["id"] for v in paths if v["outcome"] == "both_named_held"} == {"r084", "r181", "r183"}
    assert all(v["stored"] == v["recoverable"] for v in paths)

    # Adverse bound separately treating any asymmetric checkout loss as a failed release.
    def sensitivity(exclude, failed):
        d = [
            int(sessions[k, "both"]["resolved"]) * (k not in failed)
            - int(sessions[k, "files"]["resolved"])
            for k in jobs
            if k not in exclude
        ]
        return dict(n=len(d), wins=d.count(1), losses=d.count(-1), net=sum(d))

    return dict(
        counts=counts,
        absent=paths,
        dated=sorted(affected),
        mentioned=sorted(errors),
        sensitivities=dict(
            original=sensitivity(set(), set()),
            exclude_bad_commit=sensitivity(affected, set()),
            exclude_observed_date=sensitivity(errors, set()),
            fail_affected_arm=sensitivity(set(), {"r033"}),
            exclude_incomplete_tree=sensitivity({"r033"}, set()),
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    r = analyze()
    check("merge-paths.json", json.dumps(r, indent=2, sort_keys=True) + "\n", a.write)
    print(r["counts"], r["sensitivities"])
