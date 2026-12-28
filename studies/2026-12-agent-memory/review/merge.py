"""Does the writer's unedited store help a reader who can search the same handoff files?"""

import argparse
import collections
import csv
import hashlib
import io
import json
import math
import random
import statistics

from continuity import index
from filing import material
from threads import check
from verify import cutoff, flip, load, records, regrade, rows
from writers import FRAME

ROLE = "responsible"
ARMS = ("files", "both")
UNITS = ("input", "read", "write", "output")
# Integer hundredths of one fresh input token. Avoid floating-point sums across Python versions.
SCENARIOS = dict(
    reference=(100, 10, 125, 500),
    fast_cache=(100, 5, 125, 500),
    flat_cache=(100, 100, 100, 500),
    raw=(100, 100, 100, 100),
    low_output=(100, 10, 125, 200),
    high_output=(100, 10, 125, 1000),
)


def planned(filing):
    starts = {r["id"]: r["start"] for r in load("ownership")}
    authors = index(rows("ownership-jobs"))
    groups = collections.defaultdict(list)
    for k in sorted(starts):
        groups[starts[k], bool(filing[k])].append(k)
    rng = random.Random(761980)
    for g in sorted(groups):
        rng.shuffle(groups[g])
    actual = collections.Counter()
    order = []
    for pos in range(1, 65):
        choices = [
            (64 * actual[g] - pos * len(pool), g)
            for g, pool in groups.items()
            if actual[g] != len(pool)
        ]
        _, g = min(choices)
        order.append(groups[g][actual[g]])
        actual[g] += 1
    tests = records("merge")
    assert len(tests) == len(set(order)) == 64
    controls = {r["id"]: r for r in load("controls")}
    heads = {r["id"]: r["head"] for r in rows("sessions")}
    for pos, (job, k) in enumerate(zip(tests, order), 1):
        arms = list(ARMS)
        rng.shuffle(arms)
        assert job["id"] == k and job["start"] == starts[k] and job["position"] == pos
        assert job["arms"] == arms and job["writer"] == authors[k, ROLE]["session_hash"]
        assert job["base_head"] == heads[k]
        assert job["hits"] == controls[k]["hits"] and job["seal"] == controls[k]["digest"]
        assert job["extra"] == {p: f["key"] for p, f in filing[k].items()}
        assert (job["head"] != heads[k]) == bool(job["extra"])
        data = [job["seal"], job["extra"], job["head"]]
        assert (
            job["combined"]
            == hashlib.sha256(
                json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
            ).hexdigest()
        )
        assert len(job["replica"]) == len(job["prompt_hash"]) == 64
    return {r["id"]: r for r in tests}


def fields_of(k, a, job, decisions, receipt, upstream, marks):
    early = [r for r in receipt["evidence"] if r["before"]]
    mem = [r for r in receipt["natural"] if r["before"]]
    assert len(receipt["routes"]) == len(decisions) == 6
    valid = set(job["extra"].values())
    assert all(e["whole"].keys() <= valid for e in receipt["evidence"])
    assert all(len(e["tickets"]) == 6 for e in receipt["evidence"])
    for j, d in enumerate(decisions):
        x = upstream[k, ROLE, j]
        revised = j in FRAME[k]["changed"]
        bit = FRAME[k]["bits"][j]
        assert int(d["order"]) == j and d["name"] == x["name"]
        assert int(d["latest"]) == bit and int(d["old"]) == (bit ^ revised)
        assert d["expired"] == x["expired"] and int(d["revised"]) == revised
        assert int(d["correct"]) == (d["observed"] == str(bit))

        def matching(keys):
            hits = [e for e in mem if e["key"] in keys]
            return min((e["step"] for e in hits), default=0), "|".join(
                sorted({e["route"] for e in hits})
            )

        step, routes = matching(x["current_keys"].split("|"))
        prior, old_routes = matching(x["obsolete_keys"].split("|"))
        whole = [e for e in early if any(marks[h][j] == "C" for h in e["whole"])]
        first = min((e["step"] for e in whole), default=0)
        ids = [e for e in early if e["tickets"][j] == "1"]
        file_ok = any(marks[h][j] == "C" for h in valid) and not any(
            marks[h][j] in "OX" for h in valid
        )
        yield dict(
            id=k,
            arm=a,
            start=job["start"],
            field=j,
            name=d["name"],
            expired=int(x["expired"]),
            target=int(x["target"]),
            revised=int(revised),
            file_available=int(file_ok),
            store_current=int(x["unopposed"]) * int(a == "both"),
            lookup=int(x["got_lookup"]) * int(a == "both"),
            approval=int(bool(ids)),
            ticket_start=min((e["step"] for e in ids), default=""),
            ticket_routes="|".join(sorted({e["route"] for e in ids})),
            document=int(bool(whole)),
            file_start=first,
            memory=int(bool(step)),
            memory_start=step,
            memory_routes=routes,
            old_return=int(bool(prior)),
            old_routes=old_routes,
            old_implementation=int(revised and d["observed"] == d["old"]),
            correct=int(d["correct"]),
        )


def cost(r, weights):
    return sum(int(r[x]) * w for x, w in zip(UNITS, weights)) / 100


def interval(xs):
    mean = statistics.fmean(xs)
    stats = dict(n=len(xs), mean=mean)
    if len(xs) >= 2:
        span = cutoff(len(xs), 0.05) * statistics.stdev(xs) / math.sqrt(len(xs))
        stats.update(lower=mean - span, upper=mean + span, constant=not span)
    return stats


def contrast(jobs, sessions, decisions):
    if not jobs:
        return dict(n=0)

    def value(k, a):
        return int(sessions[k, a]["resolved"])

    dif = {k: value(k, "both") - value(k, "files") for k in jobs}
    ds = list(dif.values())
    domains = sorted({FRAME[k]["domain"] for k in jobs})
    out = dict(
        **interval(ds),
        wins=ds.count(1),
        losses=ds.count(-1),
        both_pass=sum(value(k, "files") * value(k, "both") for k in jobs),
        both_fail=sum(not any(value(k, a) for a in ARMS) for k in jobs),
        exact_sign=flip(ds),
    )
    cells = {d: [dif[k] for k in jobs if FRAME[k]["domain"] == d] for d in domains}
    out["domain_means"] = {d: statistics.fmean(v) for d, v in cells.items()}
    out["equal_domain"] = statistics.fmean(out["domain_means"].values())
    if len(domains) > 1:
        out["omit"] = {
            d: statistics.fmean(dif[k] for k in jobs if FRAME[k]["domain"] != d) for d in domains
        }
    scores = {}
    for a in ARMS:
        units = [sessions[k, a] for k in jobs]
        scores[a] = dict(
            passed=sum(value(k, a) for k in jobs),
            costs={
                name: statistics.fmean(cost(r, w) for r in units) for name, w in SCENARIOS.items()
            },
            tokens={x: sum(int(r[x]) for r in units) for x in UNITS},
        )
        full = [x for k in jobs for x in decisions[k, a]]
        for name in ("all", "target", "expired", "revised"):
            values = [r for r in full if name == "all" or r[name]]
            totals = {
                metric: sum(x[metric] for x in values)
                for metric in (
                    "file_available",
                    "store_current",
                    "lookup",
                    "approval",
                    "document",
                    "memory",
                    "old_return",
                    "old_implementation",
                    "correct",
                )
            }
            totals["n"] = len(values)
            for file, mem, mark in (
                (0, 0, "neither"),
                (1, 0, "document_only"),
                (0, 1, "memory_only"),
                (1, 1, "both"),
            ):
                subset = [x for x in values if x["document"] == file and x["memory"] == mem]
                totals[mark] = dict(n=len(subset), correct=sum(r["correct"] for r in subset))
            scores[a][name] = totals
    out["scores"] = scores
    out["costs"] = {
        name: interval([cost(sessions[k, "both"], w) - cost(sessions[k, "files"], w) for k in jobs])
        for name, w in SCENARIOS.items()
    }
    return out


def analyze(trials, marks):
    sessions = index(rows("merge-sessions"))
    observed = index(records("merge-delivery"))
    choices = collections.defaultdict(list)
    for d in rows("merge-decisions"):
        choices[d["id"], d["arm"]].append(d)
    upstream = index(rows("ownership-fields"), "field")
    schedule = [(k, a) for k, v in trials.items() for a in v["arms"]]
    assert (
        list(sessions) == schedule[: len(sessions)]
        and sessions.keys() == observed.keys() == choices.keys()
    )
    assert len({s["session_hash"] for s in sessions.values()}) == len(sessions)
    field = {}
    for (k, a), s in sessions.items():
        job = trials[k]
        assert all(
            s[v] == str(job[v])
            for v in ("head", "combined", "prompt_hash", "writer", "start", "seal", "position")
        )
        assert s["model"] == "opus" and s["domain"] == FRAME[k]["domain"]
        assert int(s["files"]) == len(job["extra"])
        assert s["store"] == (job["replica"] if a == "both" else "")
        fields = list(fields_of(k, a, job, choices[k, a], observed[k, a], upstream, marks))
        assert int(s["correct"]) == sum(d["correct"] for d in fields)
        assert int(s["resolved"]) == int(int(s["form"]) and s["correct"] == "6")
        field[k, a] = fields
    regrade("merge-", FRAME, choices, sessions)
    paired = [k for k in trials if all((k, a) in sessions for a in ARMS)]
    for k in paired:
        for attr in ("client", "logged", "model", "head", "combined", "writer", "prompt_hash"):
            assert sessions[k, "both"][attr] == sessions[k, "files"][attr]
    result = dict(sessions=len(sessions), missing=len(schedule) - len(sessions))
    low = high = 0
    for pair in schedule:
        s = sessions.get(pair)
        sign = 1 if pair[1] == "both" else -1
        low += sign * int(s["resolved"]) if s else min(0, sign)
        high += sign * int(s["resolved"]) if s else max(0, sign)
    result["range"] = [low / 64, high / 64]
    for group in ("all", "present", "absent", "capture", "upkeep"):
        selected = [
            k
            for k in paired
            if group in ("all", trials[k]["start"], "present" if trials[k]["extra"] else "absent")
        ]
        result[group] = contrast(selected, sessions, field)
    return result, [d for seq in field.values() for d in seq]


def main(write, plan):
    materials, marks = material()
    trials = planned({k: docs for (k, _, a), docs in materials.items() if a == ROLE})
    if plan:
        print(
            "Verified",
            len(trials),
            "history pairs and",
            sum(bool(r["extra"]) for r in trials.values()),
            "handoffs on disk",
        )
        return
    stats, fields = analyze(trials, marks)
    output = io.StringIO()
    w = csv.DictWriter(output, fieldnames=list(fields[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(fields)
    check("merge-fields.csv", output.getvalue(), write)

    # Round summaries only to make cross-version float and fmean changes immaterial.
    def clean(v):
        if isinstance(v, dict):
            return {k: clean(x) for k, x in v.items()}
        return round(v, 9) if isinstance(v, float) else v

    check("merge-results.json", json.dumps(clean(stats), sort_keys=True, indent=2) + "\n", write)
    for name in ("all", "present", "absent", "capture", "upkeep"):
        print(name, {k: v for k, v in stats[name].items() if not isinstance(v, dict)})


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--plan", action="store_true")
    a = p.parse_args()
    main(a.write, a.plan)
