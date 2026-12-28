"""Check the operational reading of the written contracts against a second implementation."""

import argparse
import json
import re
from pathlib import Path
from random import Random
from statistics import mean

from field_lab.history import digest

from .collect import write
from .effects import DEST, bundle, data, lines_of, write_summary
from .handoff import previous
from .history import FIELDS, identity, report
from .judge import execute
from .native_results import FRAME, key
from .policies import probes
from .score import get, integrity, table

SEED = 134501
FORMAT = "2026.12.a"


def parse(clause, source):
    """Return a conversion and useful boundary values. No lookup in the evaluator."""
    if clause.startswith("encode "):
        mapping = {}
        for pair in clause[7:].split(", "):
            term, value = pair.split(" as ")
            assert value[0] == value[-1] == "'" and term not in mapping
            mapping[term] = value[1:-1]
        return mapping.__getitem__, list(mapping)
    if m := re.fullmatch(
        r"send [a-z0-9 -]+ in blocks of (\d+) input units, rounding (up|down) to a whole block",
        clause,
    ):
        divisor, direction = int(m[1]), m[2]

        def convert(v):
            whole, remainder = divmod(v, divisor)
            return whole + int(direction == "up" and remainder > 0)

        return convert, [x * divisor + j for x in [1, 2, 9, 100] for j in [-1, 0, 1]]
    if m := re.fullmatch(
        r"prepend '([^']+)' to the decimal ID padded on the left with zeroes to at least (\d+) digits",
        clause,
    ):
        width, prefix = int(m[2]), m[1]
        return lambda x: prefix + str(x).zfill(width), [
            10**b + j for b in [width - 1, width] for j in [-1, 0, 1]
        ]
    if m := re.fullmatch("add ([0-9]+) to the zero-based " + re.escape(source), clause):
        amount = int(m[1])
        return lambda x: amount + x, []
    if m := re.fullmatch(
        "multiply " + re.escape(source) + " by ([0-9]+), keeping integer units", clause
    ):
        factor = int(m[1])
        return lambda x: factor * x, []
    if m := re.fullmatch(
        "set true only when " + re.escape(source) + " is at least ([0-9]+)", clause
    ):
        threshold = int(m[1])
        return lambda x: not x < threshold, [threshold - 1, threshold, threshold + 1]
    raise ValueError("Unrecognized clause: " + clause)


def job(c):
    rng = Random(SEED + c["seed"])
    _, ai = identity(c)
    checks = []
    extra = [{} for _ in range(64)]
    base, truth = probes(c)
    for j, f in enumerate(FIELDS[c["domain"]]):
        values = []
        handlers = []
        for b in (0, 1):
            matter = report(c, ai, j, 1, b, c["levels"][j])[1]
            segment = matter.split("Production requirement for ")[1].split(". Use the inbound ")[0]
            prefix, body = segment.split(" — ")
            assert prefix.startswith(f.key + " (")
            rule, choices = parse(body, f.source)
            values.extend(choices)
            handlers.append(rule)
            for r, expected in zip(base, truth, strict=True):
                v = rule(r[f.source])
                assert type(v) is type(expected[j][b]) and v == expected[j][b]
        if values and isinstance(values[0], str):
            options = sorted(set(values))
            assert set(options) == set(f.inputs)
            pool = [options[n % len(options)] for n in range(len(extra))]
        else:
            pool = sorted(set(values + [0, 1, 2, 11, 99, 999, 54321, 99999999]))
            while len(pool) < len(extra):
                pool.append(rng.randrange(10 ** rng.randint(2, 8)))
        assert len(pool) == len(extra)
        rng.shuffle(pool)
        for row, x in zip(extra, pool, strict=True):
            row[f.source] = x
        checks.append((f.source, f.key, handlers[c["bits"][j]]))

    def desired(row):
        return {key: rule(row[src]) for src, key, rule in checks}

    inputs = base + extra
    assert len({tuple(x.items()) for x in inputs}) == 72
    return inputs, [desired(x) for x in inputs]


def evaluate(truth, observed):
    """Equality of JSON outputs including field types and a separate whole-program check."""
    assert len(truth) == len(observed) > 0
    keys = list(truth[0])
    passed = dict.fromkeys(keys, True)
    valid = True
    for expected, result in zip(truth, observed, strict=True):
        actual = result.get("wire") if result.get("exact") else {}
        if set(actual) != set(expected) or result.get("mutation", True):
            valid = False
        for name in keys:
            if json.dumps(actual.get(name), allow_nan=False) != json.dumps(
                expected[name], allow_nan=False
            ):
                passed[name] = False
    return [int(passed[t]) for t in keys], int(valid and all(passed.values()))


def trial(folder, inputs, obs):
    receipt = integrity(folder)
    source = get(folder / "source.json")
    mark = dict(
        format=FORMAT,
        source=receipt["hashes"]["source.json"],
        tests=digest(json.dumps(inputs).encode()),
        initial=digest(json.dumps(obs, sort_keys=True).encode()),
    )
    path = folder / "stress.json"
    if not path.is_file():
        write(path, dict(**mark, observations=execute(source, inputs)))
    result = get(path)
    assert {a: result[a] for a in mark} == mark
    return result


def mask(bits):
    return "".join(map(str, bits))


def main(panel, root):
    prefix = "" if panel == "contracts" else panel + "-"
    originals = {key(z): z["observations"] for z in lines_of(prefix + "observations")}
    fields = bundle(data(prefix + "decisions"), key)
    sessions = data(prefix + "sessions")
    assert set(map(key, sessions)) == originals.keys() == fields.keys()
    marks = []
    pooled = {}
    for s in sessions:
        k, a = key(s)
        path = previous(root / k / a)
        old = originals[k, a]
        tests, expected = job(FRAME[k])
        result = trial(path, tests, old)
        assert result["source"] == s["submission_hash"]
        primary, solved = evaluate(expected[:8], old)
        assert primary == [
            int(q["correct"]) for q in sorted(fields[k, a], key=lambda q: int(q["order"]))
        ]
        assert solved == int(s["resolved"])
        repeated, again = evaluate(expected[:8], result["observations"][:8])
        added, more = evaluate(expected[8:], result["observations"][8:])
        strict = [int(x and y and z) for x, y, z in zip(primary, repeated, added, strict=True)]
        marks.append(
            dict(
                id=k,
                arm=a,
                primary=mask(primary),
                repeat=mask(repeated),
                additional=mask(added),
                strict=mask(strict),
                resolved=solved,
                repeated=again,
                extra=more,
                resolved_strict=int(solved and again and more),
                tests_hash=result["tests"],
                observation_hash=digest(
                    json.dumps(result["observations"], sort_keys=True).encode()
                ),
            )
        )
        pooled[k, a] = (primary, strict)

    def results(rows):
        return dict(
            n=len(rows),
            changed=sum(x["primary"] != x["repeat"] for x in rows),
            changed_job=sum(x["resolved"] != x["repeated"] for x in rows),
            primary=sum(x["primary"].count("1") for x in rows),
            strict=sum(x["strict"].count("1") for x in rows),
            lost_new=sum(
                q == "1" and r == "1" and t == "0"
                for x in rows
                for q, r, t in zip(x["primary"], x["repeat"], x["additional"], strict=True)
            ),
            resolved=sum(r["resolved"] for r in rows),
            resolved_strict=sum(r["resolved_strict"] for r in rows),
        )

    def value(k, a, metric, index):
        if metric == "resolved":
            result = next(r for r in marks if (r["id"], r["arm"]) == (k, a))
            return result["resolved_strict" if index else "resolved"]
        c = FRAME[k]
        choices = {
            "fraction": list(range(6)),
            "expired": [j for j, v in enumerate(c["levels"]) if v == "handover"],
            "revised": c["changed"],
        }[metric]
        return mean(pooled[k, a][index][j] for j in choices)

    contrasts = {}
    for question, group in bundle(data(panel + "-effects"), lambda x: x["question"]).items():
        shifts = []
        for r in group:
            k = r["id"]
            if int(r["identical"]):
                shifts.append((0, 0))
                continue
            p, q = (
                value(k, r["treatment"], r["measure"], i)
                - value(k, r["comparator"], r["measure"], i)
                for i in [0, 1]
            )
            assert abs(p - float(r["delta"])) < 1e-10
            shifts.append((p, q))
        contrasts[question] = dict(
            primary=mean(x for x, y in shifts), strict=mean(y for x, y in shifts)
        )
    table(DEST / (panel + "-stress.csv"), marks)
    summary = dict(
        all=results(marks),
        by_arm={a: results(v) for a, v in bundle(marks, lambda z: z["arm"]).items()},
        contrasts=contrasts,
    )
    write_summary(panel + "-stress", summary)
    print(summary["all"])


def check():
    for c in FRAME.values():
        tests, expected = job(c)
        twin = dict(c, bits=[1 - b for b in c["bits"]])
        assert job(twin)[0] == tests
        matches = [dict(exact=True, mutation=False, wire=q) for q in expected]
        assert evaluate(expected, matches) == ([1] * 6, 1)
        wrong = [dict(exact=True, mutation=False, wire=q) for q in job(twin)[1]]
        assert evaluate(expected, wrong) == ([0] * 6, 0)
        matches[9]["wire"] = {**matches[9]["wire"], next(iter(expected[0])): None}
        assert evaluate(expected, matches) == ([0] + [1] * 5, 0)
        assert evaluate(expected, [dict(x, mutation=True) for x in matches])[-1] == 0
    assert evaluate([{"flag": True}], [dict(exact=True, mutation=False, wire={"flag": 1})]) == (
        [0],
        0,
    )
    print(
        len(FRAME),
        "histories. Both policies verified against original truth plus 64 new inputs each.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", choices=["check", "contracts", "joined", "handoff", "inline", "continuity"])
    p.add_argument("--root", type=Path)
    a = p.parse_args()
    if a.panel == "check":
        check()
    else:
        main(a.panel, a.root)
