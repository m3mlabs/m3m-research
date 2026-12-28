"""Restricted execution on 72 inputs for each new pair of mapping functions."""

import argparse
import copy
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from review.portfolios import read
from review.ratify_frame import expired, frame, packet, parse, signature, tag

from .collect import sha, write
from .judge import TARGET, execute
from .ratification import MATERIAL, P, inputs, logfile
from .score import get, lines
from .stress import job


def flip(c):
    other = copy.deepcopy(c)
    (j,) = set(c["changed"]).intersection(expired(c))
    other["bits"][j] = 1 - other["bits"][j]
    return other, j


def key(c, d):
    other, j = flip(c)
    same, complete = job(c)
    after, changed = job(other)
    assert same == after and len(same) == 72
    amended = d["keys"][expired(c).index(j)]
    for i in range(2):
        name = d["keys"][i]
        if name != amended:
            assert all(a[name] == b[name] for a, b in zip(complete, changed, strict=True))
        else:
            assert any(a[name] != b[name] for a, b in zip(complete, changed, strict=True))

    def trim(items):
        return [{k: r[k] for k in d["keys"]} for r in items]

    # Bind both grades to the four actual request hashes. The later amendment is
    # created in the evaluator only and cannot appear in a reader packet.
    hashes = {k: signature(packet(d, k)) for k in ("proposed", "confirmed", "source", "missing")}
    return dict(
        id=c["id"],
        packets=hashes,
        amended=amended,
        inputs=same,
        original=trim(complete),
        after=trim(changed),
    )


def run(source, probes):
    return execute({TARGET: source + "\nrender = finish\n"}, probes)


def records(source, probes):
    first = run(source, probes)
    second = run(source, probes)

    def digest(obj):
        return tag(json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False))

    a, b = digest(first), digest(second)
    return dict(
        observations=first, original_hash=a, repeat_hash=b, changed=second if a != b else []
    )


def control(c, k):
    valid = {}
    for alternate in ("original", "after"):
        keys = list(k["inputs"][0])
        index = {
            tuple(r[g] for g in keys): out for r, out in zip(k["inputs"], k[alternate], strict=True)
        }
        source = (
            "def finish(record):\n    return "
            + repr(index)
            + "[tuple(record[k] for k in "
            + repr(keys)
            + ")]\n"
        )
        assert parse(source, "stop")[0] == "program"
        result = records(source, k["inputs"])
        assert not result["changed"]
        for value, target in zip(result["observations"], k[alternate], strict=True):
            assert value == dict(wire=target, exact=True, mutation=False)
        valid[alternate] = result["original_hash"]
    rejected = records("def finish(record):\n    raise NotImplementedError\n", k["inputs"])
    assert not rejected["changed"]
    assert all(t == {"error": "NotImplementedError"} for t in rejected["observations"])
    assert valid["original"] != valid["after"]
    return dict(id=c["id"], domain=c["domain"], fail=rejected["original_hash"], **valid)


def prepare():
    inputs_list = list(inputs())
    assert len(inputs_list) == 768
    ds = {r["id"]: r for r in read(MATERIAL)}
    keys = [key(q, ds[n]) for n, q in frame().items()]
    lines(P / "ratify-checks.jsonl", keys)
    assert parse("hold", "stop") == ("hold", "")
    assert (
        parse("\x60\x60\x60python\ndef finish(record):\n    return {}\n\x60\x60\x60", "stop")[0]
        == "program"
    )
    assert parse("def finish(record):", "stop")[0] == "format"
    assert parse("HOLD", "token_cap")[0] == "capped"
    controls = [control(frame()[k["id"]], k) for k in keys[:8]]
    lines(P / "ratify-controls.jsonl", controls)
    print(len(keys), "reference keys and", len(controls), "checked domains")


def one(parent, name, row, tests):
    index = row["seq"]
    origin = logfile(parent, name, index)
    obj = get(origin)
    assert obj["assignment"] == row and obj["request_hash"] == row["request_hash"]
    assert tests["packets"][row["arm"]] == obj["request_hash"]
    data = dict(
        seq=index,
        id=row["id"],
        domain=row["domain"],
        arm=row["arm"],
        seed=row["seed"],
        model=obj["model"],
        client=obj["client"],
        finish=obj["finish"],
        **obj["tokens"],
        request_hash=obj["request_hash"],
        response=tag(obj["visible"]),
        receipt=sha(origin),
    )
    if name == "qwen":
        m = obj["metrics"]
        assert row["prompt"] == m["input_hash"] and row["tokens"] == data["input"]
        assert obj["finish"] == m["finish"] and data["output"] == m["generated"]
    kind, source = parse(obj["visible"], obj["finish"])
    data.update(status=kind, code=tag(source))
    if source:
        dest = origin.parent.parent / (name + "-evaluated") / origin.name
        dest.parent.mkdir(parents=True, exist_ok=True)
        if not dest.exists():
            write(
                dest,
                dict(
                    receipt=data["receipt"], code=data["code"], **records(source, tests["inputs"])
                ),
            )
        receipt = get(dest)
        assert receipt["receipt"] == data["receipt"] and receipt["code"] == data["code"]
        data.update(receipt)
    return data


def evaluate(parent, name, partial):
    cases = {r["id"]: r for r in read(P / "ratify-checks.jsonl")}
    rows = []
    end = False
    for row, _ in inputs():
        f = logfile(parent, name, row["seq"])
        if f.exists():
            assert not end
            rows.append(row)
        else:
            end = True
    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(lambda r: one(parent, name, r, cases[r["id"]]), rows))
    if not partial:
        lines(P / f"ratify-{name}-evidence.jsonl", result)
    print("Processed", len(rows), "sealed responses", name, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "qwen", "opus"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    if args.action == "prepare":
        prepare()
    else:
        evaluate(args.root.resolve(), args.action, args.partial)
