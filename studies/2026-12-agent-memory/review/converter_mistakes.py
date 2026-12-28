"""Rescore typed fields, including the untouched mapping and all boundary probes."""

import argparse
import json
import re
from collections import Counter, defaultdict
from itertools import combinations

import ratify_frame
import receipt_frame
import supersession_frame
from ratification import FIELDS, digest
from threads import check
from ticket_paths import emit_table
from verify import PAPER, records, rows

PANELS = {
    "ratify-opus": ("ratify", ratify_frame.frame),
    "ratify-qwen": ("ratify", ratify_frame.frame),
    "supersession": ("supersession", supersession_frame.population),
    "receipts": ("receipts", receipt_frame.population),
}
OLD = {
    "ratify": (),
    "supersession": ("sep_proposed", "sep_confirmed", "nov_proposed", "nov_confirmed"),
    "receipts": ("obsolete", "gap", "preserve", "copy"),
}


def mapping(text):
    if text.startswith("encode "):
        index = dict(re.findall(r"(\w+) as '([^']+)'", text))
        assert len(index) == 3
        return "code", index.__getitem__
    if text.startswith("prepend "):
        head, digits = re.fullmatch(r"prepend '([^']+)' .*? at least (\d+) digits", text).groups()
        return "id", lambda v: head + format(v, "0" + digits + "d")
    if text.startswith("send "):
        size, mode = re.search(r"blocks of (\d+) input units, rounding (up|down)", text).groups()
        if mode == "down":
            return "block", lambda v: v // int(size)
        return "block", lambda v: -((-v) // int(size))
    if text.startswith("set true only"):
        boundary = int(text.split("at least ")[-1])
        return "threshold", lambda v: v >= boundary
    if text.startswith("add "):
        return "offset", lambda v: v + int(text.split()[1])
    if text.startswith("multiply "):
        scale = int(text.split(" by ")[1].split(",")[0])
        return "scale", lambda v: scale * v
    raise ValueError(text)


def eq(a, b):
    return type(a) is type(b) and a == b


def reference(q, t):
    site = {}
    assert len(t["inputs"]) == len(t["original"]) == len(t["after"]) == 72
    for i in ratify_frame.expired(q):
        f = FIELDS[q["domain"]][i]
        maps = [mapping(text) for text in f.rules]
        assert maps[0][0] == maps[1][0]
        inputs = [r[f.source] for r in t["inputs"]]
        answers = []
        amended = i in q["changed"]
        assert amended == (t["amended"] == f.key)
        for (_, func), targets in zip(maps, f.results):
            assert all(eq(func(x), y) for x, y in zip(f.inputs, targets))
            answers.append([func(x) for x in inputs])
        assert answers[0][:8] != answers[1][:8]
        choice = q["bits"][i]
        for k, bit in [("original", choice), ("after", choice ^ amended)]:
            assert all(eq(x[f.key], v) for x, v in zip(t[k], answers[bit]))
        site[amended] = (f.key, maps[0][0], inputs, answers[choice], answers[choice ^ 1])
    assert site.keys() == {True, False}
    return site


def grade(inp, current, alternate, seen):
    bad = [i for i in range(len(inp)) if not eq(current[i], seen[i])]
    if not bad:
        mark = "current"
    elif all(eq(a, b) for a, b in zip(alternate, seen)):
        mark = "alternate"
    elif all(eq(a, b) for a, b in zip(inp, seen)):
        mark = "identity"
    elif all(eq(a, seen[0]) for a in seen):
        mark = "constant"
    else:
        mark = "other"
    return mark, len(bad), int(bool(bad) and bad[0] >= 8)


def detailed(name, base, entry, s, fields):
    job, arm = entry["id"], entry["arm"]
    assert (job, arm, entry["receipt"]) == (s["id"], s["arm"], s["receipt"])
    typed = int(s["form"])
    reverse = base == "supersession" and not arm.startswith("sep_")
    if typed:
        obs = entry["observations"]
        assert len(obs) == 72 and not entry["changed"] and digest(obs) == entry["original_hash"]
    out = dict(
        panel=name,
        id=job,
        arm=arm,
        domain=s["domain"],
        displayed_old=int(arm in OLD[base]),
        typed=typed,
        correct=int(s["resolved"]),
        wrong=int(s["wrong"]),
        status=s["status"],
    )
    for amended, label in ((True, "revised"), (False, "stable")):
        field, family, inp, a, b = fields[amended]
        if amended and reverse:
            a, b = b, a
        if typed:
            values = [r["wire"][field] for r in obs]
            assert all(type(x) is type(y) for x, y in zip(values, a))
            tag, errors, missed = grade(inp, a, b, values)
        else:
            tag, errors, missed = "ungraded", "", 0
        for k, v in zip(
            ("key", "family", "mark", "errors", "missed"), (field, family, tag, errors, missed)
        ):
            out[label + "_" + k] = v
    a, b = out["revised_mark"], out["stable_mark"]
    if not typed:
        outcome = "hold" if s["status"] == "hold" else "unusable"
    elif a == b == "current":
        outcome = "correct"
    elif a == "alternate":
        outcome = "old" if b == "current" else "old_and_stable"
    elif a == "current":
        outcome = "stable_only"
    elif b == "current":
        outcome = "changed_only"
    else:
        outcome = "both"
    assert out["correct"] == (outcome == "correct")
    assert out["wrong"] + out["correct"] == typed
    old = {"ratify": "delayed", "supersession": "stale", "receipts": "old"}[base]
    assert int(s[old]) == (outcome == "old")
    return dict(**out, result=outcome)


def field_counts(items):
    fields = defaultdict(Counter)
    for r in items:
        for k in ("revised_", "stable_"):
            f = fields[r[k + "family"]]
            f["n"] += 1
            f[r[k + "mark"]] += 1
            f["err"] += r["typed"] and r[k + "mark"] != "current"
            f["missed"] += r[k + "missed"]
    assert sum(f["n"] for f in fields.values()) == 2 * len(items)
    return dict(fields)


def summary(items):
    return dict(
        n=len(items),
        correct=sum(r["correct"] for r in items),
        wrong=sum(r["wrong"] for r in items),
        typed=sum(r["typed"] for r in items),
        pattern=Counter(r["result"] for r in items),
        fields=field_counts(items),
    )


def changes(pairs, a, b):
    common = [(v[a], v[b]) for v in pairs if a in v and b in v]
    result = Counter((x["result"] + "/" + y["result"]) for x, y in common)
    return dict(
        n=len(common),
        cells=result,
        **{k: sum(y[k] - x[k] for x, y in common) for k in ("correct", "wrong", "typed")},
    )


def report(observed):
    index = defaultdict(dict)
    for r in observed:
        index[r["id"]][r["arm"]] = r
    families = sorted({r[k + "_family"] for r in observed for k in ("revised", "stable")})
    groups = defaultdict(list)
    for key, arms in index.items():
        mix = {(r["revised_family"], r["stable_family"]) for r in arms.values()}
        assert len(mix) == 1
        groups["all"].append(arms)
        for tag in families:
            present = tag in next(iter(mix))
            groups[("with_" if present else "without_") + tag].append(arms)
    assert sum(len(v) for v in groups.values()) == len(index) * (1 + len(families))
    answer = {}
    arm_names = sorted({r["arm"] for r in observed})
    for name, pairs in groups.items():
        answer[name] = dict(
            n=len(pairs),
            arms={k: summary([v[k] for v in pairs if k in v]) for k in arm_names},
            pairs={a + "/" + b: changes(pairs, a, b) for a, b in combinations(arm_names, 2)},
        )
    return answer


def run(name, write):
    base, fn = PANELS[name]
    jobs = fn()
    tests = {t["id"]: reference(jobs[t["id"]], t) for t in records(base + "-checks")}
    assert list(tests) == list(jobs)
    if name == "receipts":
        evidence = records("receipts-evidence-1")
        if (PAPER / "receipts-evidence-2.jsonl").exists():
            evidence += records("receipts-evidence-2")
    else:
        evidence = records(name + "-evidence")
    sessions = rows(name + "-sessions")
    assert len(evidence) == len(sessions) == len({(r["id"], r["arm"]) for r in sessions})
    out = [detailed(name, base, x, r, tests[r["id"]]) for x, r in zip(evidence, sessions)]
    stem = name + "-mistakes"
    emit_table(stem, out, write)
    results = report(out)
    check(stem + ".json", json.dumps(results, indent=2, sort_keys=True) + "\n", write)
    for k, d in results["all"]["arms"].items():
        print(
            name,
            k,
            d["n"],
            d["wrong"],
            d["pattern"].get("old", 0),
            d["pattern"].get("stable_only", 0),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--only", choices=list(PANELS), nargs="+")
    args = p.parse_args()
    for label in args.only or PANELS:
        run(label, args.write)
