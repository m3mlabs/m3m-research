"""Read the customer documents directly. Check both solutions, then count switches."""

import argparse
import json
import re
from collections import Counter, defaultdict

from sensitivity import group_check
from threads import check
from ticket_paths import emit_table
from verify import infer, load, records, rows


def clause(document):
    title, rule = document.strip().splitlines()
    assert title.endswith(" | approved")
    key, instruction = rule.split(" — ")
    required = key.split()[3]
    method, tail = instruction.split(". Use the inbound ")
    return required, tail.split()[0], method


def peer(method, key, value):
    words = method.split()
    if words[0] == "set":
        assert key == words[4]
        return value > int(words[-1]) - 1
    if words[0] == "encode":
        options = dict(entry.split(" as ") for entry in method[7:].split(", "))
        return options[value].strip("'")
    if words[0] == "multiply":
        assert words[1] == key
        return value * int(words[3].rstrip(","))
    if words[0] == "prepend":
        size = int(words[-2])
        return words[1].strip("'") + str(value).rjust(size, "0")
    assert words[0] == "add" and words[-1] == key
    return int(words[1]) + value


def canonical(m):
    # Type-sensitive for these JSON values, including bool versus integer.
    return json.dumps(m, sort_keys=True, separators=(",", ":"), allow_nan=False)


def expected(d, t):
    block, other = sorted(map(clause, d["expired"]), key=lambda v: not v[-1].startswith("charges"))
    k, x, policy = block
    h, y, rule = other
    assert x != y and k != h and set(d["keys"]) == {k, h}
    size, direction = re.fullmatch(
        r"charges accrue in blocks of (\d+) input units, rounding (up|down) to a whole block",
        policy,
    ).groups()
    width = int(size)
    adjust = width - 1 if direction == "up" else 0
    targets = []
    for name, factor, edition in [("count", 1, "original"), ("amount", width, "after")]:
        value, test = [int(v) for v in re.findall(r"= (\d+)", d["samples"][name])]
        assert test > 0 and test % width == 0 and test // width * factor == value
        assert test not in {j[x] for j in t["inputs"]}
        target = [
            {k: ((r[x] + adjust) // width) * factor, h: peer(rule, y, r[y])} for r in t["inputs"]
        ]
        assert len(target) == 72 and canonical(target) == canonical(t[edition])
        targets.append(canonical([dict(exact=True, mutation=False, wire=a) for a in target]))
    assert targets[0] != targets[1]
    return targets, k, h, typeof_pair(target[0], k, h)


def typeof_pair(r, k, h):
    return (type(r.get(k)), type(r.get(h)))


def classify(r, t):
    targets, k, h, types = t
    out = r.get("observations", [])
    if len(out) != 72 or r.get("changed"):
        return "F"
    value = canonical(out)
    if value in targets:
        return "CA"[targets.index(value)]
    if all(
        a.get("exact")
        and not a["mutation"]
        and set(a["wire"]) == {k, h}
        and typeof_pair(a["wire"], k, h) == types
        for a in out
    ):
        return "W"
    return "F"


def inspect():
    tests = {t["id"]: t for t in records("units-checks")}
    jobs = {t["id"]: t for t in records("units-packets")}
    solutions = {k: expected(d, tests[k]) for k, d in jobs.items()}
    events = records("units-evidence")
    sessions = rows("units-sessions")
    assert len(events) == len(sessions) == 1152
    all_obs = defaultdict(dict)
    for r, s in zip(events, sessions):
        k = r["id"]
        arm = r["arm"]
        a = classify(r, solutions[k])
        assert (s["id"], s["arm"], s["receipt"]) == (k, arm, r["receipt"])
        assert [int(s[v]) for v in ("form", "count", "amount")] == [a != "F", a == "C", a == "A"]
        assert arm not in all_obs[k]
        all_obs[k][arm] = (a, r["code"])
    assert len(all_obs) == len(jobs) == 192
    for k, j in jobs.items():
        q = all_obs[k]
        case = dict(id=k, domain=j["domain"], plain=q["plain"][0], zero=q["zero"][0])
        for where, prefix in [("linked", ""), ("indexed", "index_")]:
            (a, f), (b, g) = [q[prefix + key] for key in ("count", "amount")]
            case[where] = a + b
            case[where + "_same"] = int(f == g and "F" not in (a, b))
            if case[where + "_same"]:
                assert a == b
        yield case


def results(out):
    report = {}
    for r in ("linked", "indexed"):
        states = Counter(j[r] for j in out)
        total = sum((k[0] == "C") * n + (k[1] == "A") * n for k, n in states.items())
        report[r] = dict(
            cells=states,
            passes=total,
            same_code=sum(j[r + "_same"] for j in out),
            same_rule=states["AA"] + states["CC"],
            responsive=states["CA"],
            reversed=states["AC"],
        )
    diff = [int(j["indexed"] == "CA") - int(j["linked"] == "CA") for j in out]
    domains = [j["domain"] for j in out]
    report["joint"] = dict(
        both=sum(j["indexed"] == j["linked"] == "CA" for j in out),
        gain=diff.count(1),
        loss=diff.count(-1),
        estimate=infer(diff, 0.05),
        groups=group_check(diff, domains),
    )
    for mode, action in (("mem", "linked"), ("index", "indexed")):
        old = load("units-results")["summaries"]["all"]["joint"][mode]
        assert report[action]["responsive"] == old["cells"]["11"]
        assert report[action]["passes"] == sum(v * k.count("1") for k, v in old["cells"].items())
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    out = list(inspect())
    summary = results(out)
    emit_table("receiver-choices", out, a.write)
    check("receiver-choices.json", json.dumps(summary, indent=2, sort_keys=True) + "\n", a.write)
    print(summary)
