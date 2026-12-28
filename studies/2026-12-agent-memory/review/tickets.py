"""M. Inspect the assigned input contrast, with all tasks retained in missingness bounds."""

import argparse
import json
from collections import Counter
from statistics import fmean, median

from sensitivity import bounds, group_check
from threads import check
from ticket_paths import ARMS, TEXT, emit_table, observe, plan
from triage_cost import RATES, UNITS, interval
from verify import infer, records, rows

PAIRS = (("summary", "archive"), ("summary", "source"), ("source", "archive"))


def measure(v):
    return interval(v) if len(v) > 1 else {"n": len(v), "mean": v[0] if v else None}


def weighted(row, rate):
    return sum(int(row[key]) * w for key, w in zip(UNITS, RATES[rate]))


def pricing(frame, observed, a, b):
    summary = {}
    for field in (*UNITS, "seconds", *RATES):

        def val(row):
            return weighted(row, field) if field in RATES else float(row[field])

        reader, joint, comparable, author = [], [], [], []
        for job in frame:
            key = job["id"]
            reader.append(val(observed[key, a]))
            comparable.append(val(observed[key, b]))
            author.append(val(job["writer"]) if a == "summary" else 0)
            joint.append(reader[-1] + author[-1])
        effect = [v - w for v, w in zip(reader, comparable)]
        total = [v - w for v, w in zip(joint, comparable)]
        summary[field] = dict(
            treated=fmean(reader),
            baseline=fmean(comparable),
            author=fmean(author),
            reading=measure(effect),
            all_in=measure(total),
            reader_median=median(effect),
            one_median=median(total),
        )
    return summary


def observed_pairs(frame, obs, a, b):
    return [j for j in frame if all((j["id"], u) in obs for u in (a, b))]


def interval_if_missing(frame, obs, a, b, ambiguous):
    def span(r):
        if r is None or (ambiguous and r["unclear"]):
            return (0, 1)
        return (r["resolved"], r["resolved"])

    lower, upper = 0, 0
    for j in frame:
        if "summary" not in j["real"] and {a, b} == {"summary", "archive"}:
            continue
        x, y = [span(obs.get((j["id"], u))) for u in (a, b)]
        lower += x[0] - y[1]
        upper += x[1] - y[0]
    return dict(lower=lower / len(frame), upper=upper / len(frame))


def shifts(matched, obs, a, b, field="resolved"):
    v = [(obs[j["id"], a][field], obs[j["id"], b][field]) for j in matched]
    d = [x - y for x, y in v]
    return dict(
        n=len(v),
        treated=sum(x for x, _ in v),
        base=sum(y for _, y in v),
        wins=d.count(1),
        losses=d.count(-1),
        net=sum(d),
    )


def groups(frame):
    for row in frame:
        yield "clipped" if row["job"]["clipped"] else "complete_request", row
        yield "proposal" if row["proposal"] else "no_proposal", row
        yield "choice" if row["program"] else "other", row
        yield "long" if int(row["writer"]["source_tokens"]) > 460 else "short", row
        yield "archive_or_source" if row["job"]["status"] == "abstention" else "note", row
        if row["program"]:
            yield "choice_" + row["label"]["agreement"], row


def differences(frame, obs, a, b):
    matched = observed_pairs(frame, obs, a, b)
    keys = [j["id"] for j in matched]
    d = [obs[k, a]["resolved"] - obs[k, b]["resolved"] for k in keys]
    report = dict(
        planned=len(frame),
        observed=shifts(matched, obs, a, b),
        missing=interval_if_missing(frame, obs, a, b, False),
        uncertain=interval_if_missing(frame, obs, a, b, True),
    )
    if not matched:
        return report
    if len(d) > 1:
        report["main"] = infer(d, 0.05)
        report["bounded"] = bounds(d, 20)
    clusters = [j["project"] for j in matched]
    if len(set(clusters)) >= 2:
        report["project_signs"] = group_check(d, clusters)
        report["projects"] = {}
        for label in sorted(set(clusters)):
            indices = [i for i, c in enumerate(clusters) if c == label]
            report["projects"][label] = dict(
                **shifts([matched[i] for i in indices], obs, a, b),
                without=fmean(v for v, c in zip(d, clusters) if c != label),
            )
    buckets = {}
    for name, job in groups(matched):
        buckets.setdefault(name, []).append(job)
    report["strata"] = {key: shifts(samples, obs, a, b) for key, samples in buckets.items()}
    choice = [j for j in matched if j["program"]]
    report["executable"] = shifts(choice, obs, a, b, "choice")
    report["selector"] = shifts(choice, obs, a, b, "selector")
    report["strict"] = shifts(matched, obs, a, b, "double")
    report["cost"] = pricing(matched, obs, a, b)
    report["edit_identical"] = sum(
        bool(obs[k, a]["patch"]) and obs[k, a]["patch"] == obs[k, b]["patch"] for k in keys
    )
    report["reading"] = {}
    for key in ("pre_discussion", "pre_separate", "pre_target", "pre_thread"):
        q = [
            j
            for j in matched
            if (key != "pre_target" or j["target"])
            and all(obs[j["id"], s][key] is not None for s in (a, b))
        ]
        report["reading"][key] = shifts(q, obs, a, b, key)
    # These are repeated identities across two different operating conditions.
    triage = {(r["id"], r["arm"]): int(r["resolved"]) for r in rows("triage-repairs")}
    joint = Counter(f"{triage[k, a] - triage[k, b]}/{v}" for k, v in zip(keys, d))
    report["earlier_current"] = dict(joint)
    return report


def usage(frame, obs, a):
    enrolled = [j for j in frame if (j["id"], a) in obs]
    entries = [obs[r["id"], a] for r in enrolled]
    count = dict(n=len(entries), reused=sum(bool(r["reuse"]) for r in entries))
    for field in [
        "attempts",
        "edited",
        "timing",
        "verified",
        "meter",
        "unmatched",
        "denied",
        "calls",
        "no_return",
        "failed",
        "clipped",
        "hook_error",
        "resolved",
        "double",
        "unclear",
        "disagree",
        "ask_status",
        "ask_lookup",
        "ask_show",
    ]:
        count[field] = sum(r[field] for r in entries)
    count["sessions_with_denial"] = sum(r["denied"] > 0 for r in entries)
    count["clipped_sessions"] = sum(r["clipped"] > 0 for r in entries)
    count["no_attempt"] = sum(r["attempts"] == 0 for r in entries)
    count["mixed"] = sum(r["saw_manual"] and r["saw_auto"] for r in entries)
    count["editor_both"] = sum(
        bool(r["pre_handoff"] and r["pre_discussion"]) for r in entries if r["attempts"]
    )
    for name in TEXT:
        for t in ("saw_", "pre_"):
            count[t + name] = sum(r[t + name] or 0 for r in entries)
    cases = [obs[j["id"], a] for j in enrolled if j["program"]]
    count["source_eligible"] = sum(bool(j["target"]) for j in enrolled)
    count["proposed"] = sum(bool(j["proposal"]) for j in enrolled)
    count["choice"] = dict(
        n=len(cases),
        **{
            k: sum(r[k] or 0 for r in cases)
            for k in (
                "pre_target",
                "pre_handoff",
                "choice",
                "choice_unclear",
                "selector",
                "resolved",
            )
        },
        choice_only=sum(r["choice"] and not r["resolved"] for r in cases),
        job_only=sum(r["resolved"] and not r["choice"] for r in cases),
        note_stated=sum(j["label"]["note"] == "stated" for j in enrolled if j["program"]),
    )
    return count


def clean(v):
    if isinstance(v, float):
        return round(v, 8)
    if isinstance(v, (tuple, list)):
        return [clean(x) for x in v]
    if isinstance(v, dict):
        return {k: clean(y) for k, y in v.items()}
    return v


def summarize(jobs, physical, session_rows, edits):
    observed = {(r["id"], r["arm"]): r for r in session_rows}
    assert len(observed) == len(session_rows)
    comparisons = {a + "_" + b: differences(jobs, observed, a, b) for a, b in PAIRS}
    return clean(
        dict(
            physical=physical,
            planned=sum(len(j["real"]) for j in jobs),
            reused=len(session_rows) - physical,
            changes=edits,
            checks=len(
                {
                    (r["id"], r["patch"])
                    for r in session_rows
                    if r.get("choice") is not None and r["patch"]
                }
            ),
            attempted=Counter(r["status"] for r in session_rows if not r["reuse"]),
            models=Counter(r["client"] for r in session_rows if not r["reuse"]),
            reachable=sum(bool(j["mock"].get("full")) for j in jobs),
            arms={a: usage(jobs, observed, a) for a in ARMS},
            comparisons=comparisons,
        )
    )


def main(a):
    jobs = list(plan())
    print(
        "Verified schedule",
        len(jobs),
        "full handoff on simulated request",
        sum(bool(r["mock"].get("full")) for r in jobs),
    )
    if a.inputs:
        return
    actual = records("ticket-returns")
    sessions, edits = observe(jobs, actual, rows("ticket-repairs"))
    report = summarize(jobs, len(actual), sessions, edits)
    emit_table("tickets-sessions", sessions, a.write)
    check("ticket-results.json", json.dumps(report, indent=2, sort_keys=True) + "\n", a.write)
    print("Distinct edits", edits, "in", len(actual), "native sessions")
    for name, r in report["comparisons"].items():
        print(name, r["observed"], r.get("main"), r["uncertain"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--inputs", action="store_true")
    main(p.parse_args())
