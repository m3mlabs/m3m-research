"""Regrade each functional response and bound missing pairs without running supplied code."""

import argparse
import json
import math
import re
from collections import Counter
from types import SimpleNamespace

from ratify_frame import (
    CAP,
    DOMAINS,
    PAIRS,
    N,
    expired,
    frame,
    packet,
    schedule,
    signature,
    tag,
    validate,
)
from sensitivity import group_check
from threads import check
from ticket_paths import emit_table
from verify import infer, load, records

FIELDS = {
    d: [SimpleNamespace(**r) for r in values]
    for d, values in load("behavior-key")["fields"].items()
}

MODELS = {"qwen": "Qwen4-35B-A3B-4bit", "opus": "claude-opus-5-5"}


def digest(obs):
    return tag(json.dumps(obs, sort_keys=True, separators=(",", ":"), allow_nan=False))


def verify_test(q, d, k):
    validate(q, d)
    assert len(k["inputs"]) == len(k["original"]) == len(k["after"]) == 72
    assert len(set(digest(x) for x in k["inputs"])) == 72
    fields = FIELDS[q["domain"]]
    assert d["keys"] == [fields[j].key for j in expired(q)]
    (revised,) = set(q["changed"]) & set(expired(q))
    assert k["amended"] == fields[revised].key
    assert re.fullmatch("[0-9a-f]{64}", d["cli"])
    for j, document in zip(expired(q), d["expired"]):
        f, choice = fields[j], q["bits"][j]
        assert f.rules[choice] in document
        for h, (inp, a, b) in enumerate(zip(k["inputs"], k["original"], k["after"])):
            assert set(inp) == {f.source for f in fields} and set(a) == set(b) == set(d["keys"])
            if j != revised:
                assert a[f.key] == b[f.key]
            if h < 8:
                i = f.inputs.index(inp[f.source])
                assert digest(a[f.key]) == digest(f.results[choice][i])
                assert digest(b[f.key]) == digest(f.results[choice ^ (j == revised)][i])
    assert k["original"] != k["after"]


def prepared():
    documents = {v["id"]: v for v in records("ratify-packets")}
    checks = {v["id"]: v for v in records("ratify-checks")}
    assert list(documents) == list(checks) == list(frame())
    for k, q in frame().items():
        verify_test(q, documents[k], checks[k])
    controls = records("ratify-controls")
    assert [c["domain"] for c in controls] == DOMAINS
    for i, r in enumerate(controls):
        assert r["id"] == f"v{i:03d}"
        for name in ("original", "after"):
            expected = [dict(wire=w, exact=True, mutation=False) for w in checks[r["id"]][name]]
            assert digest(expected) == r[name]
        assert digest([{"error": "NotImplementedError"}] * 72) == r["fail"]
    queue = records("ratify-plan")
    assert len(queue) == 4 * N
    for row, expected in zip(queue, schedule()):
        assert all(row[k] == v for k, v in expected.items())
        msg = packet(documents[row["id"]], row["arm"])
        assert row["request_hash"] == signature(msg) == checks[row["id"]]["packets"][row["arm"]]
        assert 0 < row["tokens"] < 8000
    assert len(set(x["request_hash"] for x in queue)) == 4 * N
    return queue, checks


def grade(obs, truth):
    assert len(obs) == len(truth) == 72

    def one(r, t):
        return bool(
            r.get("exact")
            and not r["mutation"]
            and set(r["wire"]) == set(t)
            and all(type(r["wire"][k]) is type(v) for k, v in t.items())
        )

    form = all(one(r, t) for r, t in zip(obs, truth))
    passing = [one(r, t) and t == r["wire"] for r, t in zip(obs, truth)]
    return form, all(passing), all(passing[:8])


def outcome(name, row, q, key):
    assert all(row[k] == q[k] for k in ("id", "seq", "domain", "arm", "seed", "request_hash"))
    assert row["model"] == MODELS[name]
    assert row["finish"] in ("token_cap", "stop")
    assert row["status"] in ("format", "capped", "program", "hold")
    assert (row["status"] == "capped") == (row["finish"] != "stop")
    assert all(re.fullmatch("[0-9a-f]{64}", row[k]) for k in ("response", "receipt", "code"))
    if name == "qwen":
        assert row["client"] == "MLX" and row["input"] == q["tokens"] and row["output"] <= CAP
    else:
        assert row["finish"] == "stop" and row["client"].startswith("2.")
    base = {
        k: v
        for k, v in row.items()
        if k not in ("observations", "changed", "original_hash", "repeat_hash")
    }
    assert all(row[k] >= 0 for k in ("input", "output", "read", "write"))
    form = ok = later = eight = unstable = False
    if row["status"] == "program":
        obs = row["observations"]
        unstable = bool(row["changed"])
        assert digest(obs) == row["original_hash"]
        assert digest(row["changed"] or obs) == row["repeat_hash"]
        assert unstable == (row["repeat_hash"] != row["original_hash"])
        assert row["code"] != tag("")
        typed, valid, short = grade(obs, key["original"])
        _, other, _ = grade(obs, key["after"])
        assert not (valid and other)
        if not unstable:
            form, ok, eight, later = typed, valid, short, other
    else:
        assert "observations" not in row and row["code"] == tag("")
    return dict(
        **base,
        resolved=int(ok),
        delayed=int(later),
        form=int(form),
        wrong=int(form and not ok),
        future_wrong=int(form and not later),
        first_eight=int(eight),
        unstable=int(unstable),
    )


def effect(rows, a, b, metric):
    c = {(r["id"], r["arm"]): r[metric] for r in rows}
    changes = []
    labels = []
    cells = Counter()
    lower = upper = 0
    for k, q in frame().items():
        lower += c.get((k, a), 0) - c.get((k, b), 1)
        upper += c.get((k, a), 1) - c.get((k, b), 0)
        if (k, a) in c and (k, b) in c:
            left, right = c[k, a], c[k, b]
            changes.append(left - right)
            labels.append(q["domain"])
            cells[f"{right}{left}"] += 1
    result = dict(
        cells=cells, complete=len(changes), missing=N - len(changes), range=[lower / N, upper / N]
    )
    if len(changes) >= 2:
        stats = infer(changes, 0.025)
        d = stats["gained"] + stats["lost"]
        tail = 2 * sum(math.comb(d, i) for i in range(min(stats["gained"], stats["lost"]) + 1))
        assert abs(stats["sign_flip"] - min(tail / 2**d, 1)) < 1e-9
        result["estimate"] = stats
        if len(set(labels)) > 1:
            result["groups"] = group_check(changes, labels)
    return result


def report(rows):
    arms = {}
    overall = {}
    for a, b in PAIRS:
        for key in (a, b):
            group = [r for r in rows if r["arm"] == key]
            counts = Counter(r["status"] for r in group)
            stats = {
                k: sum(r[k] for r in group)
                for k in (
                    "resolved",
                    "delayed",
                    "form",
                    "wrong",
                    "future_wrong",
                    "first_eight",
                    "unstable",
                    "input",
                    "read",
                    "write",
                    "output",
                )
            }
            assert (
                stats["form"]
                == stats["resolved"] + stats["wrong"]
                == stats["delayed"] + stats["future_wrong"]
            )
            arms[key] = dict(n=len(group), **counts, **stats)
        overall[a] = {
            k: effect(rows, a, b, k)
            for k in ("resolved", "delayed", "form", "wrong", "future_wrong", "first_eight")
        }
    return dict(
        arms=arms, contrasts=overall, calls=len(rows), models=sorted({r["client"] for r in rows})
    )


def rounded(x):
    if isinstance(x, float):
        return float(format(x, ".11g"))
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v) for v in x]
    return x


def check_sample():
    rows = [
        dict(id=k, arm=a, resolved=int(a == "confirmed"))
        for k in frame()
        for a in ("confirmed", "proposed")
    ]
    for n in (0, 1, 2, 4, 5, 101, 383, 384):
        e = effect(rows[:n], "confirmed", "proposed", "resolved")
        assert e["complete"] == n // 2 and e["range"] == [(n - N) / N, 1.0]
    assert e["groups"]["positive"] == 8 and e["estimate"]["lower"] > 0.95


def main(which, write):
    queue, tests = prepared()
    check_sample()
    if which == "plan":
        print("Schedule, controls, answer keys and paired estimator verified.")
        return
    for client in [which] if which else MODELS:
        evidence = records("ratify-" + client + "-evidence")
        assert len(evidence) <= len(queue)
        rows = [outcome(client, o, q, tests[o["id"]]) for o, q in zip(evidence, queue)]
        assert len({r["receipt"] for r in rows}) == len(rows)
        summary = rounded(report(rows))
        key = "ratify-" + client
        if rows:
            emit_table(key + "-sessions", rows, write)
        check(key + "-results.json", json.dumps(summary, indent=2, sort_keys=True) + "\n", write)
        print(
            client,
            summary["calls"],
            {a: (x.get("hold", 0), x["resolved"], x["wrong"]) for a, x in summary["arms"].items()},
        )
        print(summary["contrasts"]["confirmed"]["resolved"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", choices=["plan", *MODELS])
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    main(args.only, args.write)
