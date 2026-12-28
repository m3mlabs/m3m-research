"""Tabulate proposed, denied and returned memory writes against the K writer endpoints."""

import argparse
import collections
import json
import statistics

from threads import check, read, rows
from writers import ARMS, FRAME, index, key, schedule


def summary(ledger, jobs):
    counts = collections.Counter()
    for entry in ledger:
        j = jobs[key(entry)]
        assert j["session_hash"] == entry["session"]
        raw = entry["calls"]
        assert int(j["denied_memory_write"]) == sum(r["status"] == "denied" for r in raw)
        for r in raw:
            assert 0 <= r["issued"] < r["result"] and len(r["command"]) == 64
            assert len(r["tickets"]) == 6 and set(r["tickets"]) <= set("01")
            assert r["verbs"] and set(r["verbs"]) <= set(["link", "update", "retire", "confirm"])
            assert r["kind"] in {"reason", "json", "keep", "retire", "help"}
            assert r["status"] in {"error", "denied", "returned"}
            assert bool(r["diagnosis"]) == (r["status"] == "error")
        ops = [r for r in raw if r["kind"] != "help"]
        refused = [r for r in ops if r["status"] == "denied"]
        errors = [r for r in ops if r["status"] == "error"]
        ok = [r for r in ops if r["status"] == "returned"]
        attempts = [r for r in ops if r["kind"] in ("reason", "json")]
        for r in errors:
            counts["error_" + r["diagnosis"]] += 1
        counts["jobs"] += 1
        counts["help_denied"] += sum(r["status"] == "denied" and r["kind"] == "help" for r in raw)
        counts["operations"] += len(ops)
        counts["attempt"] += bool(ops)
        counts["reason_attempt"] += bool(attempts)
        counts["denied"] += bool(refused)
        counts["denied_calls"] += len(refused)
        counts["denied_multiple"] += sum(len(r["verbs"]) > 1 for r in refused)
        counts["denied_json"] += sum(r["kind"] == "json" for r in refused)
        counts["error"] += bool(errors)
        counts["error_calls"] += len(errors)
        counts["returned"] += bool(ok)
        counts["returned_calls"] += len(ok)
        counts["changed"] += int(j["changed"])
        counts["changed_despite"] += int(j["changed"]) * bool(refused)
        counts["returned_later"] += any(u["issued"] > r["result"] for r in refused for u in ok)
        counts["no_attempt_files"] += not ops and bool(int(j["extra_files"]))
        if ops and len(refused) == len(ops):
            counts["only_denials"] += 1
            counts["only_with_file"] += bool(int(j["extra_files"]))
            c = FRAME[j["id"]]
            targets = (
                c["changed"]
                if j["start"] == "upkeep"
                else [i for i, v in enumerate(c["levels"]) if v == "handover"]
            )
            hit = sum(any(r["tickets"][i] == "1" for r in refused) for i in targets)
            counts["only_named_targets"] += hit
            counts["only_targets"] += len(targets)
            counts["only_every_ticket"] += hit == len(targets)
            assert not int(j["changed"]) and not float(j["got_lookup"])
    pre = statistics.mean(float(jobs[key(q)]["got_lookup"]) for q in ledger)
    return dict(
        counts, observed=pre, replace_only_denials=pre + counts["only_denials"] / len(ledger)
    )


def main(write):
    jobs = index(read("ownership-jobs"))
    ledger = rows("writer-attempts")
    assert list(jobs) == schedule() == list(index(ledger))
    stats = {}
    for a in ARMS:
        by = stats[a] = {}
        for start in ("all", "capture", "upkeep"):
            batch = [r for r in ledger if r["arm"] == a and start in ("all", r["start"])]
            by[start] = summary(batch, jobs)
        print(a, by["all"])
    check("writer-friction.json", json.dumps(stats, sort_keys=True, indent=2) + "\n", write)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
