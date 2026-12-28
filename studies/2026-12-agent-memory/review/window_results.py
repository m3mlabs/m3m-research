"""Use the same analysis on original observations, then on the exact unfilled suffix too."""

import argparse
import json

import late_results
import queue_audit
import queue_results
import quiet_results
from local_window import PATHS, lock
from ratification import rounded
from threads import check
from ticket_paths import emit_table
from verify import load, records


def calls(queue, late, quiet):
    return {**queue["calls"], **late["costs"]["calls"], "quiet": quiet["calls"]}


def comparisons(queue, late, quiet):
    for stage in ("capture", "upkeep"):
        for name, rec in queue["values"][stage + "_partial"]["comparisons"].items():
            yield (
                "allocation-" + name,
                640,
                rec["n"],
                rec.get("estimate", {}).get("mean", rec.get("single_difference")),
                rec["range"],
            )
    for period, n, label in (("past", 739, "rank-late"), ("recent", 247, "rank-recent")):
        r = late[period]["all"]
        assert r["n"] == n
        yield label, n, r["usable"], r.get("comparison", {}).get("mean"), r["range"]
    for name in quiet_results.PRIMARY:
        r = quiet["groups"]["all"]["differences"][name]
        yield "quiet-" + name, 640, r["paired"], r.get("estimate", {}).get("mean"), r["bounds"]


def compare(old, recent):
    out = []

    def view(item, name):
        _, n, obs, m, (low, high) = item
        assert 0 <= obs <= n and -1 <= low <= high <= 1
        if obs == n:
            assert low == high == m
        return {name + "_n": obs, name + "_mean": m, name + "_min": low, name + "_max": high}

    for a, b in zip(comparisons(*old), comparisons(*recent)):
        assert a[:2] == b[:2] and a[2] <= b[2]
        assert a[4][0] <= b[4][0] + 1e-8 and b[4][1] <= a[4][1] + 1e-8
        if a[2] == b[2]:
            assert a[3] == b[3]
        out.append(dict(contrast=a[0], scheduled=a[1], **view(a, "first"), **view(b, "combined")))
    assert len(out) == len({v["contrast"] for v in out}) == 9
    return out


def run(write):
    current = [load(k + "-results") for k in ("queue", "late", "quiet")]
    complete = calls(*current)
    seal = lock()
    first = current[:]
    counts = {}
    if seal:
        original = {k: t["n"] for k, t in seal["streams"].items()}
        for k in PATHS:
            n = original[k]
            if k == "queue_writer":
                choices = records("queue-choices")
                assert len(choices) >= n
                n += sum(bool(r["again"]) for r in choices[:n])
            assert n <= complete[k]
            counts[k] = n
        if any(counts[k] < complete[k] for k in ("queue_writer", "queue_reader")):
            data = queue_audit.sessions(queue_audit.audit(), False, original=True)
            first[0] = rounded(queue_results.report(*data)[0])
        if any(counts[k] < complete[k] for k in ("late_writer", "late_reader")):
            first[1] = rounded(late_results.analyze(False, original=True))
        if counts["quiet"] < complete["quiet"]:
            first[2] = quiet_results.analyze(*quiet_results.inventory(original=True))
    else:
        counts = complete.copy()
        assert counts == {k: n + 32 * (k == "queue_writer") for k, (_, n) in PATHS.items()}
    assert counts == calls(*first)
    additional = {k: complete[k] - counts[k] for k in PATHS}
    item = dict(original=counts, additional=additional, combined=complete)
    for i, name in enumerate(("queue", "late", "quiet")):
        if first[i] is not current[i]:
            item[name] = first[i]
    check("window-results.json", json.dumps(item, sort_keys=True, indent=2) + "\n", write)
    report = compare(first, current)
    emit_table("window-comparisons", report, write)
    print("Original", counts, "additional", additional)
    for q in report:
        print(q["contrast"], q["first_n"], q["combined_n"], q["first_min"], q["first_max"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
