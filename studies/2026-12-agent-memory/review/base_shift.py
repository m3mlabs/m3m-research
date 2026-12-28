"""Separate two sources of movement in an outcome-selected comparison."""

import argparse
import collections
import json
import statistics

from verify import PAPER, records, rows


def frame():
    earlier = {r["id"]: r for r in rows("opportunity")}
    old = {(r["id"], r["arm"]): r for r in rows("strong-repairs")}
    first = {k for k, r in earlier.items() if r["transfer"] == "restates"}
    second = {k for k, r in earlier.items() if r["point"] == "visible" and r["conveys"] == "yes"}
    rep = {r["id"] for r in records("replication")}
    triage = {r["id"] for r in records("triage")}
    assert len(second) == 71 and len(first) == 45 and len(first & second) == 38
    assert len(rep) == 107 and len(rep & second) == 53
    assert len(triage) == 114 and len(triage & second) == 44 and len(rep & triage) == 72
    return set(earlier), old, first, second, rep, triage


def score(record):
    return int(record["resolved"])


def summary(old, ids):
    def total(arm):
        return sum(score(old[k, arm]) for k in ids)

    def signs(a, b):
        ds = [score(old[k, a]) - score(old[k, b]) for k in ids]
        return [ds.count(1), ds.count(-1)]

    return dict(
        n=len(ids),
        archive=total("archive"),
        summary=total("summary"),
        source=total("source"),
        summary_archive=signs("summary", "archive"),
        summary_source=signs("summary", "source"),
        source_archive=signs("source", "archive"),
        reused=sum(old[k, "summary"]["request"] == old[k, "archive"]["request"] for k in ids),
    )


def movement(fresh, old, ids, arm, n):
    obs = [r for r in fresh if r["arm"] == arm and r["id"] in ids]
    assert collections.Counter(r["id"] for r in obs) == {k: n for k in ids}
    differences = []
    for r in obs:
        earlier = old[r["id"], arm]
        assert earlier["request"] == r["request"]
        assert earlier["model"] == r["model"]
        differences.append(score(r) - score(earlier))
    return dict(
        n=len(ids),
        draw=n,
        initial=sum(score(old[k, arm]) for k in ids),
        later=sum(score(r) for r in obs),
        shift=statistics.mean(differences),
        gains=differences.count(1),
        losses=differences.count(-1),
    )


def split(fresh, old, selection, ids, repeat):
    out = {}
    fields = ["archive", "summary"] if repeat else ["archive"]
    for label, jobs in [("yes", ids & selection), ("other", ids - selection)]:
        out[label] = {a: movement(fresh, old, jobs, a, 3 if repeat else 1) for a in fields}
        if repeat:
            s, b = out[label]["summary"], out[label]["archive"]
            out[label]["initial"] = (s["initial"] - b["initial"]) / len(jobs)
            out[label]["later"] = (s["later"] - b["later"]) / (3 * len(jobs))
    for a in fields:
        out[a + "_movement"] = out["yes"][a]["shift"] - out["other"][a]["shift"]
    if repeat:
        for when in ("initial", "later"):
            out[when] = out["yes"][when] - out["other"][when]
        assert (
            abs(out["later"] - out["initial"] - out["summary_movement"] + out["archive_movement"])
            < 1e-10
        )
    return out


def run(stage):
    universe, old, first, second, rep, triage = frame()
    result = {}
    for group, ids in [
        ("full", universe),
        ("rep", rep),
        ("triage", triage),
        ("both", triage & rep),
    ]:
        result[group] = {
            key: summary(old, batch)
            for key, batch in [("yes", ids & second), ("other", ids - second)]
        }
    assert result["full"]["yes"]["summary_archive"] == [7, 0]
    assert result["full"]["other"]["summary_archive"] == [0, 7]
    if stage == "plan":
        return result
    new = rows("triage-repairs")
    result["retest"] = split(new, old, second, triage, False)
    result["overlap_triage"] = split(new, old, second, triage & rep, False)
    if stage == "complete":
        fresh = rows("replication-repairs")
        if len(fresh) == 642:
            result["primary"] = split(fresh, old, first, rep, True)
            result["alternative"] = split(fresh, old, second, rep, True)
            result["overlap_rep"] = split(fresh, old, second, rep & triage, True)
        else:
            result["incomplete"] = len(fresh)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("stage", choices=["plan", "triage", "complete"], nargs="?", default="complete")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    report = run(a.stage)
    for k, v in report.items():
        print(k, v)
    if a.stage == "complete":
        path = PAPER / "base-shift.json"
        body = json.dumps(report, indent=2, sort_keys=True) + "\n"
        if a.write and not path.exists():
            path.write_text(body)
        assert path.read_text() == body
