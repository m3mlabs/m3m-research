"""Check all nine focused and broad displays, rescoring both converter specifications."""

import argparse
import json
import math
from collections import Counter
from statistics import fmean, stdev

from ratification import FIELDS, digest, outcome, rounded, verify_test
from ratify_frame import expired, signature
from receipt_frame import ARMS, ORDERS, N, message, population, schedule, verify_display
from sensitivity import group_check
from threads import check
from ticket_paths import emit_table
from verify import PAPER, cutoff, infer, records

PRIMARY = {
    "preservation": ("gap", "preserve"),
    "authorship": ("copy", "preserve"),
    "redundancy": ("archive", "current"),
    "narrow": ("focus", "current"),
}
FOLLOW = {
    "filtering": ("preserve", "filter"),
    "focus": ("archive", "focus"),
    "copies": ("archive", "repeat"),
    "format": ("repeat", "current"),
    "restore": ("gap", "archive"),
    "remove": ("obsolete", "archive"),
    "repair": ("obsolete", "current"),
}
ALL = {**PRIMARY, **FOLLOW}
METRICS = (
    "resolved",
    "wrong",
    "old",
    "older_field",
    "current_field",
    "delivered",
    "risk1",
    "risk5",
    "hold",
)


def worlds(q, d, k):
    verify_test(q, d, k)
    verify_display(q, d)
    t = d["twin"]
    sites = expired(q)
    assert t["other_changed"] == sorted(set(q["changed"]) ^ set(sites))
    assert t["other_bits"] == [b ^ (j in sites) for j, b in enumerate(q["bits"])]
    assert len(t["other_answers"]) == 8
    assert t["requests"] == [signature(message(d, "gap", v)) for v in ORDERS]
    for i, j in enumerate(sites):
        f = FIELDS[q["domain"]][j]
        a = q["bits"][j]
        b = a ^ (j in q["changed"])
        assert b == t["other_bits"][j] ^ (j in t["other_changed"])
        assert f.rules[b] in d["july"][i] and f.rules[b] in d["old"]
        assert f.rules[a] in d["quote"] and f.rules[a] in d["confirmed"]
        for h, answer in enumerate(t["other_answers"]):
            assert set(answer) == set(d["keys"])
            col = f.inputs.index(k["inputs"][h][f.source])
            assert digest(answer[f.key]) == digest(f.results[a ^ 1][col])
        assert any(
            digest(y[f.key]) != digest(x[f.key])
            for x, y in zip(k["original"][:8], t["other_answers"])
        )
    assert t["other_answers"] != k["original"][:8] and t["other_answers"] != k["after"][:8]


def preflight():
    packets = {d["id"]: d for d in records("receipts-packets")}
    checks = {d["id"]: d for d in records("receipts-checks")}
    controls = {d["id"]: d for d in records("receipts-controls")}
    queue = records("receipts-plan")
    frame = population()
    assert list(packets) == list(frame) == list(checks) and len(frame) == N
    assert list(controls) == list(frame)[:8]
    for k, q in frame.items():
        d, t = packets[k], checks[k]
        worlds(q, d, t)
        if k in controls:
            rec = controls[k]
            assert rec["domain"] == q["domain"]
            for field in ("original", "after"):
                assert (
                    digest([dict(exact=True, wire=v, mutation=False) for v in t[field]])
                    == rec[field]
                )
            assert digest([{"error": "NotImplementedError"}] * 72) == rec["fail"]
        assert set(t["packets"]) == set(ARMS)
    assert len(queue) == len(set(q["request_hash"] for q in queue)) == len(ARMS) * N
    assert len(set(q["prompt"] for q in queue)) == len(queue)
    old = set(
        r["request_hash"] for name in ("ratify", "supersession") for r in records(name + "-plan")
    )
    for r, job in zip(queue, schedule()):
        assert all(r[k] == v for k, v in job.items())
        k, arm = r["id"], r["arm"]
        msg = message(packets[k], arm, r["display"])
        assert signature(msg) == checks[k]["packets"][arm] == r["request_hash"]
        assert r["request_hash"] not in old and 0 < r["tokens"] <= 6144
    counts = Counter((r["arm"], r["domain"], r["display"]) for r in queue)
    assert len(counts) == len(ARMS) * 8 * 2 and set(counts.values()) == {40}
    return queue, checks


def assess(r, q, k):
    row = outcome("qwen", r, q, k)
    typed, ok, old = row["form"], row["resolved"], row["delayed"]
    state = r["status"]
    older = current = 0
    if typed:
        state = "right" if ok else "earlier" if old else "other"
        name = k["amended"]
        current, older = (
            int(
                all(
                    digest(v["wire"][name]) == digest(t[name])
                    for v, t in zip(r["observations"], k[s])
                )
            )
            for s in ("original", "after")
        )
        assert not (older and current) and ok <= current and old <= older
    elif state == "program":
        state = "unusable"
    return dict(
        **row,
        state=state,
        display=q["display"],
        older_field=older,
        current_field=current,
        old=old,
        delivered=typed,
        hold=int(state == "hold"),
        risk1=ok - row["wrong"],
        risk5=ok - 5 * row["wrong"],
    )


def paired(values, alpha, width=1):
    result = dict(n=len(values))
    if not len(values):
        return result
    result["mean"] = fmean(values)
    if len(values) < 2:
        return result
    if width == 1:
        answer = infer(values, alpha)
        a, b = answer["gained"], answer["lost"]
        tail = sum(math.comb(a + b, v) for v in range(min(a, b) + 1))
        assert abs(min(2 * tail / 2 ** (a + b), 1) - answer["sign_flip"]) < 1e-11
        return answer
    h = cutoff(len(values), alpha) * stdev(values) / math.sqrt(len(values))
    if not h:
        h = 2 * width * (1 - (alpha / 2) ** (1 / len(values)))
    return dict(**result, lower=result["mean"] - h, upper=result["mean"] + h)


def comparison(index, cases, a, b, primary, extra):
    both = [k for k in cases if (k, a) in index and (k, b) in index]
    out = dict(
        left=a, right=b, unpaired=len(cases) - len(both), cells=Counter(), transitions=Counter()
    )
    pairs = [(index[k, a], index[k, b]) for k in both]
    differences = [y["resolved"] - x["resolved"] for x, y in pairs]
    for x, y in pairs:
        out["cells"][str(x["resolved"]) + str(y["resolved"])] += 1
        out["transitions"][x["state"] + "/" + y["state"]] += 1
    out["range"] = [
        sum(
            index.get((k, b), {}).get("resolved", w) - index.get((k, a), {}).get("resolved", 1 - w)
            for k in cases
        )
        / len(cases)
        for w in (0, 1)
    ]
    out["estimate"] = paired(differences, 0.0125 if primary else 0.05)
    if len(pairs) == len(cases):
        assert out["range"] == [out["estimate"]["mean"]] * 2
    if not extra:
        return out
    domains = [index[k, a]["domain"] for k in both]
    if len(set(domains)) > 1:
        out["groups"] = group_check(differences, domains)
    out["other"] = {
        v: paired([y[v] - x[v] for x, y in pairs], 0.05, {"risk1": 2, "risk5": 6}.get(v, 1))
        for v in METRICS
        if v != "resolved"
    }
    out["tokens"] = {v: sum(y[v] - x[v] for x, y in pairs) for v in ("input", "output")}
    return out


def distribution(items):
    d = Counter(r["state"] for r in items)
    totals = {
        k: sum(r[k] for r in items)
        for k in (*METRICS, "first_eight", "unstable", "input", "output")
    }
    assert d["right"] == totals["resolved"] and d["earlier"] == totals["old"]
    assert d["earlier"] + d["other"] == totals["wrong"]
    return dict(n=len(items), states=d, **totals)


def interaction(index, cases):
    arms = ("current", "repeat", "preserve", "copy")
    common = [k for k in cases if all((k, a) in index for a in arms)]
    d = [sum(v * index[k, t]["resolved"] for v, t in zip([1, -1, -1, 1], arms)) for k in common]
    return dict(
        estimate=paired(d, 0.05, 2), unpaired=len(cases) - len(common), effects=Counter(map(str, d))
    )


def report(sessions):
    index = {(x["id"], x["arm"]): x for x in sessions}
    assert len(index) == len(sessions)
    choices = {r["id"]: r for r in schedule()}
    out = {}
    for name in ["all", *ORDERS, *sorted({q["domain"] for q in choices.values()})]:
        cases = [k for k, r in choices.items() if name in ("all", r["display"], r["domain"])]
        selection = {a: distribution([index[k, a] for k in cases if (k, a) in index]) for a in ARMS}
        changes = {
            k: comparison(index, cases, a, b, name == "all" and k in PRIMARY, name == "all")
            for k, (a, b) in ALL.items()
        }
        out[name] = dict(
            arms=selection,
            comparisons=changes,
            interaction=interaction(index, cases),
            planned=len(cases),
        )
    return rounded(dict(calls=len(sessions), scheduled=N * len(ARMS), summaries=out))


def test():
    order = list(schedule())
    cases = list(population())
    # One matched win and one observed control with a missing partner.
    d = {
        (cases[0], "gap"): dict(resolved=0, state="hold"),
        (cases[0], "preserve"): dict(resolved=1, state="right"),
        (cases[1], "gap"): dict(resolved=1, state="right"),
    }
    a = comparison(d, cases, "gap", "preserve", True, False)
    assert a["range"] == [(2 - N) / N, (N - 1) / N] and a["estimate"]["mean"] == 1
    assert len(order) == N * len(ARMS)
    for count in (0, 1, 2, N):
        example = {
            (k, a): dict(resolved=int(a == "copy"), state="right" if a == "copy" else "hold")
            for k in cases[:count]
            for a in ("gap", "copy")
        }
        est = comparison(example, cases, "gap", "copy", True, False)
        assert est["range"] == [(2 * count - N) / N, 1.0]
        assert est["unpaired"] == N - count
        assert est["transitions"]["hold/right"] == count
        if count > 1:
            assert est["estimate"]["upper"] == 1.0


def run(args):
    test()
    queue, checks = preflight()
    print(N, "histories", len(queue), "inputs", max(d["tokens"] for d in queue), "maximum")
    if args.inputs:
        return
    answers = records("receipts-evidence-1")
    if (PAPER / "receipts-evidence-2.jsonl").exists():
        assert len(answers) == N * len(ARMS) // 2
        answers += records("receipts-evidence-2")
    assert 0 < len(answers) <= len(queue)
    assert len({a["receipt"] for a in answers}) == len(answers)
    sessions = [assess(x, q, checks[q["id"]]) for x, q in zip(answers, queue)]
    emit_table("receipts-sessions", sessions, args.write)
    result = report(sessions)
    check("receipts-results.json", json.dumps(result, sort_keys=True, indent=2) + "\n", args.write)
    for name, t in result["summaries"]["all"]["arms"].items():
        print(name, t["n"], t["resolved"], t["wrong"], t["old"])
    for k, d in result["summaries"]["all"]["comparisons"].items():
        e = d["estimate"]
        print(k, *(e.get(v) for v in ("n", "mean", "lower", "upper", "sign_flip")))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--inputs", action="store_true")
    run(p.parse_args())
