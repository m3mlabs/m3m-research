"""Issue handoffs with identical instructions and a crossed change in source availability."""

import argparse
import json
import re
from collections import Counter, defaultdict
from random import Random
from statistics import fmean

from decisions import constant, digest
from sensitivity import bounds, group_check
from test_evidence import validate
from threads import check
from ticket_paths import emit_table, hashes, observe, plan
from tickets import clean, groups, pricing, shifts, usage
from verify import infer, records, rows

ARMS = ("absent", "preserved", "available", "linked")
BASE = {"preserved": "absent", "linked": "available"}
CHANGES = {
    "lost": {"preserved": 1, "absent": -1},
    "kept": {"linked": 1, "available": -1},
    "source": {"available": 1, "absent": -1},
    "source_with_note": {"linked": 1, "preserved": -1},
    "interaction": {"preserved": 1, "absent": -1, "linked": -1, "available": 1},
}


def overlap(frame, saved):
    assert len(saved) == len(frame)
    examples = []
    assert sum(r["documents"] for r in saved) == 33031
    for entry, r in zip(frame, saved):
        assert r["id"] == entry["id"]
        assert r["archive"] == entry["job"]["earlier"] and r["documents"] == entry["job"]["worklog"]
        assert r["target"] == entry["target"] and r["proposal"] == entry["proposal"]
        assert len(r["matches"]) == entry["comments"]
        for n, m in enumerate(r["matches"], 1):
            assert m["index"] == n and m["chars"] > 0
            assert m["url"] == [False, 0]
            assert (m["prefix"] is None) == (m["chars"] < 64)
            for key in ("prefix", "body"):
                if m[key] and any(m[key]):
                    examples.append((r["id"], n, key, m[key]))
                    assert n not in (r["target"], r["proposal"])
    assert sorted(examples) == [
        ("pydata__xarray-3527", 6, "body", [False, 2]),
        ("sympy__sympy-25110", 1, "prefix", [True, 0]),
    ]
    return sum(len(r["matches"]) for r in saved)


def design():
    original = {e["id"]: e for e in plan()}
    rng = Random(6241219)
    keys = sorted(original)
    rng.shuffle(keys)
    prompt = constant("ticket_prepare.py", "BRIEF")
    hint = "The current issue's comments are available at worklog/discussion.txt. "
    assert prompt.count(hint) == 1
    expected = digest(prompt.replace(hint, ""))
    version = {r["id"]: r for r in rows("specification-language")}
    schedule = records("unmarked")
    assert [row["id"] for row in schedule] == keys
    for i, entry in enumerate(schedule, 1):
        k = entry["id"]
        old = original[k]
        j = old["job"]
        arms = list(ARMS)
        rng.shuffle(arms)
        assert entry["arms"] == arms and entry["position"] == i and entry["prompt"] == expected
        assert entry["request"] == j["issue"]
        assert all(entry[v] == j[v] for v in ["objects", "base", "earlier", "discussion", "note"])
        hashes(entry, "ancestry")
        assert re.fullmatch("[a-f0-9]{40}", entry["blob"])
        mock = {}
        fallback = {}
        for note, control in BASE.items():
            branch = entry[control]
            assert branch["status"] in {"linked", "rejected", "abstention"}
            assert (branch["status"] == "abstention") == (j["chars"] == 0)
            mock[note] = mock[control] = branch["head"]
            if branch["status"] != "linked":
                fallback[note] = control
                assert note not in entry["probe"]
            else:
                test = entry["probe"][note]
                assert test["chars"] >= 0 and (not test["full"] or test["chars"] > 0)
        assert len({*mock.values(), j["head"], j["base"], j["landing"]}) == 5
        assert all(re.fullmatch("[a-f0-9]{40}", h) for h in mock.values())
        yield dict(
            old,
            sequence=i,
            real=[x for x in arms if x not in fallback],
            arms=arms,
            mock=mock,
            fallback=fallback,
            trial=entry,
            specification=version[k],
        )


def span(frame, obs, weights, allow_unclear):
    # Cancel shared sessions first. The same unknown output cannot be both 0 and 1.
    lo = hi = 0
    for j in frame:
        w = defaultdict(int)
        for arm, value in weights.items():
            w[j["fallback"].get(arm, arm)] += value
        for arm, weight in w.items():
            row = obs.get((j["id"], arm))
            if row is None or (allow_unclear and row["unclear"]):
                lo += min(0, weight)
                hi += max(0, weight)
            else:
                v = row["resolved"] * weight
                lo += v
                hi += v
    return [lo / len(frame), hi / len(frame)]


def strata(jobs):
    yield from groups(jobs)
    for j in jobs:
        yield ("week" if int(j["writer"]["lead"]) >= 604800 else "recent"), j
        s = j["specification"]
        yield ("firm" if int(s["firm"]) else "other_support"), j
        yield ("added" if int(s["added"]) else "not_added"), j
        yield "evidence_" + s["early"], j


def value(obs, k, weights, field="resolved"):
    return sum(obs[k, arm][field] * w for arm, w in weights.items())


def analysis(frame, obs, name, weights):
    linked = name in ("lost", "kept")
    matched = [j for j in frame if all((j["id"], a) in obs for a in weights)]
    d = [value(obs, j["id"], weights) for j in matched]
    report = dict(
        n=len(d),
        histogram=Counter(d),
        missing=span(frame, obs, weights, False),
        uncertain=span(frame, obs, weights, True),
    )
    if not d:
        return report
    group = [j["project"] for j in matched]
    if len(d) > 1:
        multiplier = len(weights) // 2
        v = [x / multiplier for x in d]
        summary = infer(v, 0.025 if linked else 0.05)
        for field in ("mean", "lower", "upper"):
            summary[field] *= multiplier
        report["main"] = summary
        report["bounded"] = [multiplier * x for x in bounds(v, 40 if linked else 20)]
    if len(set(group)) > 1:
        report["sensitivity"] = group_check(d, group)
    report["projects"] = {}
    for p in sorted(set(group)):
        other = [x for x, who in zip(d, group) if who != p]
        subset = [x for x, who in zip(d, group) if who == p]
        report["projects"][p] = dict(
            n=len(subset), net=sum(subset), mean=fmean(subset), omit=fmean(other) if other else None
        )
    report["double"] = sum(value(obs, j["id"], weights, "double") for j in matched)
    if len(weights) == 4:
        report["joint"] = Counter(
            str((value(obs, j["id"], CHANGES["lost"]), value(obs, j["id"], CHANGES["kept"])))
            for j in matched
        )
        return report
    a, b = weights
    assert weights[a] == 1 and weights[b] == -1
    report["observed"] = shifts(matched, obs, a, b)
    report["strict"] = shifts(matched, obs, a, b, "double")
    split = defaultdict(list)
    for tag, job in strata(matched):
        split[tag].append(job)
    report["strata"] = {k: shifts(grp, obs, a, b) for k, grp in split.items()}
    for attr in ("selector", "choice"):
        report[attr] = shifts([j for j in matched if j["program"]], obs, a, b, attr)
    if linked:
        # Reuse the one-use author and six alternative token prices of M.
        aliases = {
            (j["id"], label): obs[j["id"], arm]
            for j in matched
            for label, arm in [("summary", a), ("archive", b)]
        }
        report["cost"] = pricing(matched, aliases, "summary", "archive")
        report["earlier"] = {}
        for title in ("triage-repairs", "tickets-sessions"):
            prior = {(r["id"], r["arm"]): int(r["resolved"]) for r in rows(title)}
            report["earlier"][title] = Counter(
                f"{prior[j['id'], 'summary'] - prior[j['id'], 'archive']}/{v}"
                for j, v in zip(matched, d)
            )
    return report


def comparisons(jobs, seq):
    obs = {(r["id"], r["arm"]): r for r in seq}
    assert len(seq) == len(obs)
    return {k: analysis(jobs, obs, k, w) for k, w in CHANGES.items()}


def publication(jobs, seq, write):
    obs = {(r["id"], r["arm"]): r for r in seq}
    final = set()
    for j in jobs:
        for a in j["arms"]:
            r = obs.get((j["id"], a))
            if not r:
                continue
            assert bool(r["reuse"]) == (a in j["fallback"])
            if a not in BASE:
                assert not r["saw_handoff"]
            if a in ("preserved", "absent"):
                assert not r["saw_separate"]
            if not r["reuse"]:
                assert r["session_hash"] not in final
                final.add(r["session_hash"])
    stats = comparisons(jobs, seq)
    info = dict(
        planned=sum(len(r["real"]) for r in jobs),
        observed=len(final),
        shared=len(seq) - len(final),
        status=Counter(x["status"] for x in seq if not x["reuse"]),
        clients=Counter(x["client"] for x in seq if not x["reuse"]),
        contrasts=stats,
        arms={a: usage(jobs, obs, a) for a in ARMS},
        full={
            a: sum(j["trial"]["probe"].get(a, {}).get("full", False) for j in jobs) for a in BASE
        },
    )
    prior = {(r["id"], r["arm"]): r for r in rows("tickets-sessions")}
    assert not final.intersection(x["session_hash"] for x in prior.values())
    info["earlier_access"] = {}
    for a, b in [("available", "archive"), ("linked", "summary")]:
        both = [(obs[j["id"], a], prior[j["id"], b]) for j in jobs if (j["id"], a) in obs]
        info["earlier_access"][a] = {
            key: Counter(f"{y[key]}/{x[key]}" for x, y in both)
            for key in ("pre_separate", "saw_discussion", "pre_thread", "resolved")
        }
    task_rows = []
    for j in jobs:
        k = j["id"]
        row = dict(
            id=k,
            number=j["number"],
            project=j["project"],
            class_=j["label"]["class_"],
            proposal=int(bool(j["proposal"])),
            check=int(bool(j["program"])),
            basis=j["specification"]["early"],
            days=int(j["writer"]["lead"]) // 86400,
            tokens=j["writer"]["source_tokens"],
        )
        for a in ARMS:
            r = obs.get((k, a), {})
            for name in (
                "resolved",
                "pre_discussion",
                "pre_handoff",
                "choice",
                "selector",
                "unclear",
            ):
                row[a + "_" + name] = r.get(name)
        for key, w in CHANGES.items():
            row[key] = value(obs, k, w) if all((k, a) in obs for a in w) else None
        task_rows.append(row)
    emit_table("unmarked-sessions", seq, write)
    emit_table("unmarked-effects", task_rows, write)
    check("unmarked-results.json", json.dumps(clean(info), indent=2, sort_keys=True) + "\n", write)
    return info


def main(args):
    jobs = list(design())
    n = overlap(jobs, records("unmarked-overlap"))
    assert n == 485
    print("Assigned", len(jobs), "comments", n, "scheduled", sum(len(j["real"]) for j in jobs))
    if args.inputs:
        return
    tests = validate(records("unmarked-evidence"), ["unmarked"])
    check("unmarked-tests.json", json.dumps(tests, indent=2, sort_keys=True) + "\n", args.write)
    seq, unique = observe(jobs, records("unmarked-returns"), rows("unmarked-repairs"))
    assert unique == tests["total"].get("submissions", 0)
    results = publication(jobs, seq, args.write)
    for name, rec in results["contrasts"].items():
        print(name, rec["histogram"], rec.get("main"), rec["uncertain"])


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--inputs", action="store_true")
    main(cli.parse_args())
