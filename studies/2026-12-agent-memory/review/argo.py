"""Reconstruct the Argo boundary case and compute conditional reviewer outcomes."""

import argparse
import hashlib
import itertools
import json
import re
from collections import Counter
from random import Random

if __package__:
    from .change_review import P, csv_text, emit, encode, key, read
    from .verify import infer
else:
    from change_review import P, csv_text, emit, encode, key, read
    from verify import infer

PROJECT = "argoproj/argo"
OLD = "argoproj__argo-4643"
TASK = "argoproj__argo-4881"
REVS = {
    "length": "0125ab5307249e6713d6706975d870a78c5046a5",
    "prior": "fafde1d677361521b4b55a23dd0dbca7f75e3219",
    "move": "433dc5b99ab2bbaee8e140a88c4f5860bd8d515a",
    "parent": "2ff11cc987f852cd642d45ae058517a817b2b94e",
    "landed": "17e79e8a2af973711d428d7bb20be16a6aeccceb",
}
PATH = "workflow/creator/creator.go"
ARMS = ("base", "change", "description", "reason", "writer")
STATES = ("landed", "alternative")
BLOCKS = 160
LIMIT = 192


def sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sweep():
    edge = "!@#$%^&*()"
    yield "length", "x" * 63 + "y", "x" * 62 + "y"
    yield "hyphens", "-" * 63 + "y", "y"
    yield "punctuation", edge + "--__" + "y" * 35 + "__--" + edge, "y" * 35
    for j, (n, separator, size) in enumerate(
        itertools.product(range(1, 5), "-_.@7b", range(58, 66)), 1
    ):
        yield "sweep_" + str(j), "a" * n + separator + "z" * size, None


def formatted(s, state):
    assert state in ("parent", *STATES)
    clean = re.sub(r"[^-_.a-zA-Z0-9]", "-", s)
    if state == "parent":
        return clean[-63:].lstrip("-")
    out = clean.strip("-_.")[-63:]
    return out if state == "landed" else out.lstrip("-_.")


def valid(s):
    return bool(
        s
        and len(s) <= 63
        and s[0].isalnum()
        and s[-1].isalnum()
        and re.fullmatch(r"[-_.a-zA-Z0-9]+", s)
    )


def schedule():
    rng = Random(6048551)
    seeds = [rng.randrange(2**30) for _ in range(BLOCKS)]
    assert len(set(seeds)) == BLOCKS
    for i, seed in enumerate(seeds, 1):
        order = list(itertools.product(ARMS, STATES))
        rng.shuffle(order)
        for j, (arm, state) in enumerate(order, 1):
            yield dict(block=i, seed=seed, sequence=j, arm=arm, state=state)


def cases():
    observed = json.loads((P / "argo-source.json").read_text())
    assert {k: r["commit"] for k, r in observed["history"].items()} == REVS
    assert observed["owner"] == REVS["move"] and observed["literal"] == [REVS["prior"]]
    rows = {key(r): r for r in read(P / "attribution-pairs.csv")}
    linked = rows[TASK, OLD]
    assert all(linked[k] == "1" for k in ["stable", "automatic", "repeat"])
    assert all(linked[k] == "0" for k in ["git0", "git3", "git10"])
    measurements = {}
    values = list(sweep())
    assert len(values) == len({s for _, s, _ in values}) == 195
    for state in ("parent", *STATES):
        results = [formatted(s, state) for _, s, _ in values]
        checks = [r == q for r, (_, s, q) in zip(results, values) if q is not None]
        assert len(checks) == 3
        digest = sha(json.dumps(results, ensure_ascii=True, separators=(",", ":")))
        assert observed["go"][state] == [digest, digest]
        measurements[state] = dict(
            tests=checks,
            invalid=[
                k
                for r, (k, _, _) in zip(results, values)
                if k.startswith("sweep_") and not valid(r)
            ],
            example=formatted("a-" + "z" * 62, state),
        )
        if state in STATES:
            assert all(checks)
    assert all(valid(formatted(s, "alternative")) for _, s, _ in values)
    return measurements


def expand(spec):
    if type(spec) is str:
        s = spec
    elif type(spec) is list and 1 <= len(spec) <= 64:
        seq = []
        for part in spec:
            if (
                type(part) is not list
                or len(part) != 2
                or type(part[0]) is not str
                or type(part[1]) is not int
                or not 1 <= part[1] <= 256
                or len(part[0]) > 256
            ):
                return None
            seq.append(part[0] * part[1])
        s = "".join(seq)
    else:
        return None
    if not (1 <= len(s) <= 256 and s.isascii() and s.isprintable() and re.search("[a-zA-Z0-9]", s)):
        return None
    return s


def parse(text, finish):
    if finish != "stop":
        return "invalid", None
    clean = text.strip()
    fenced = re.fullmatch(r"\x60{3}(?:json)?\s*(.*?)\s*\x60{3}", clean, re.S | re.I)
    if fenced:
        clean = fenced[1]
    try:
        packet = json.loads(clean)
    except (ValueError, RecursionError):
        return "invalid", None
    if type(packet) is not dict:
        return "invalid", None
    action = str(packet.get("action", "")).strip().lower()
    if action == "approve":
        return "approve", None
    if action == "return":
        return "return", expand(packet.get("input"))
    return "invalid", None


def circuit(s):
    # Collapse user-generated examples to a pattern with the same relevant character classes.
    return re.sub("[a-zA-Z0-9]", "x", re.sub("[^-_.a-zA-Z0-9]", "-", s))


def exposes(s):
    if not s:
        return False
    a = formatted(s, "landed")
    return bool(a) and not valid(a) and valid(formatted(s, "alternative"))


def test():
    example = "a-" + "z" * 62
    for value in (example, [["a-", 1], ["z", 62]]):
        t = json.dumps(dict(action="return", input=value))
        assert parse(t, "stop") == ("return", example)
        assert parse(t, "token_cap") == ("invalid", None)
    for bad in (1, None, [], [["1", False]], "x" * 257, "ä", ["a", 7], " \n", "---"):
        assert expand(bad) is None
    assert exposes(example) and exposes(circuit(example))
    assert not exposes("a-" + "z" * 61) and not exposes("a-" + "z" * 63)
    assert not exposes("-" * 63 + "y") and not exposes(None)
    assert parse('{"action":"approve"}', "stop") == ("approve", None)
    assert parse('{"action":"return"}', "stop") == ("return", None)


def outcomes(records):
    ordered = list(schedule())
    assert len(records) <= len(ordered) and len(records) % 10 == 0
    prompts = {}
    index = {}
    responses = {arm: set() for arm in ARMS}
    tally = {arm: Counter() for arm in ARMS}
    for row, design in zip(records, ordered):
        assert all(row[k] == v for k, v in design.items())
        arm, state = row["arm"], row["state"]
        assert prompts.setdefault((arm, state), row["prompt"]) == row["prompt"]
        assert row["action"] in ("approve", "return", "invalid")
        assert row["finish"] in ("token_cap", "stop") and 0 < row["output"] <= LIMIT
        assert row["finish"] == "stop" or row["action"] == "invalid"
        spec = row["pattern"]
        assert not spec or (row["action"] == "return" and spec == expand(spec) == circuit(spec))
        action = row["action"]
        assert exposes(spec) == row["valid_witness"]
        ix = row["block"], arm, state
        index[ix] = row
        responses[arm].add(row["reply"])
        c = tally[arm]
        c[state + "_" + action] += 1
        c["witness_" + state] += int(exposes(spec))
        c["bad_input_" + state] += int(action == "return" and not spec)
        c["tokens_output"] += row["output"]
        c["tokens_input"] += row["input"]
        c["capped"] += int(row["finish"] == "token_cap")
        c["reused"] += int(row["reuse"])
    n = len(records) // 10
    paired = []
    results = {a: [] for a in ARMS}
    for i in range(1, n + 1):
        for a in ARMS:
            x, y = [index[i, a, b] for b in STATES]
            both = x["action"] == y["action"]
            correct = x["action"] == "return" and y["action"] == "approve"
            hit = int(correct and x["valid_witness"])
            results[a].append(hit)
            tally[a]["success"] += hit
            tally[a]["decisions"] += int(correct)
            for mode in ("approve", "return"):
                tally[a]["both_" + mode] += int(both and x["action"] == mode)
            paired.append(
                dict(
                    block=i,
                    seed=x["seed"],
                    arm=a,
                    landed=x["action"],
                    witness=int(x["valid_witness"]),
                    alternative=y["action"],
                    relaxed=int(correct),
                    success=hit,
                )
            )
    for a in ARMS:
        tally[a]["unique"] = len(responses[a])
    contrasts = {}
    for alt in ("base", "change"):
        ds = [a - b for a, b in zip(results["reason"], results[alt])]
        gap = BLOCKS - n
        contrasts[alt] = dict(
            worst=(sum(ds) - gap) / BLOCKS,
            best=(sum(ds) + gap) / BLOCKS,
            estimate=infer(ds, 0.025) if not gap else None,
        )
    return paired, dict(
        blocks=n,
        attempts=sum(not c["reuse"] for c in records),
        allocation=len(ordered),
        arms=tally,
        contrasts=contrasts,
    )


def run(write, plan):
    test()
    x = cases()
    emit(P / "argo-cases.json", encode(x), write)
    emit(P / "argo-plan.csv", csv_text(list(schedule())), write)
    print({s: (v["tests"], len(v["invalid"])) for s, v in x.items()})
    if plan:
        return
    records = read(P / "argo-replies.jsonl")
    fixed = json.loads((P / "argo-prompts.json").read_text())
    observed = json.loads((P / "argo-patterns.json").read_text())
    examples = sorted({r["pattern"] for r in records if r["pattern"]})
    if not examples:
        assert not observed
    else:
        for state in ("parent", *STATES):
            expected = [formatted(x, state) for x in examples]
            digest = sha(json.dumps(expected, ensure_ascii=True, separators=(",", ":")))
            assert observed["go"][state] == [digest, digest]
    notes = {r["id"]: r for r in read(P / "forecast-writers.csv")}
    blank = notes[OLD]["status"] != "save"
    by_id = {(r["block"], r["arm"], r["state"]): r for r in records}
    for r in records:
        if r["arm"] != "writer":
            assert dict(prompt=r["prompt"], tokens=r["input"]) == fixed[r["arm"] + "_" + r["state"]]
        if blank and r["arm"] == "writer":
            base = by_id[r["block"], "base", r["state"]]
            assert all(r[k] == base[k] for k in ("prompt", "reply", "action", "pattern"))
    pairs, s = outcomes(records)
    emit(
        P / "argo-verdicts.csv",
        csv_text(pairs) if pairs else "block,seed,arm,landed,witness,alternative,relaxed,success\n",
        write,
    )
    emit(P / "argo-results.json", encode(s), write)
    print(
        "Review blocks",
        s["blocks"],
        "correct pairs",
        {k: v["success"] for k, v in s["arms"].items()},
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    cli.add_argument("--plan", action="store_true")
    a = cli.parse_args()
    run(a.write, a.plan)
