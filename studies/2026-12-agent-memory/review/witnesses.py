"""Check literal examples, diagnostic reinterpretations, and the steps to a useful test."""

import argparse
import json
import re
from collections import Counter

if __package__:
    from .argo import (
        ARMS,
        P,
        circuit,
        emit,
        encode,
        expand,
        exposes,
        formatted,
        parse,
        read,
        sha,
        valid,
    )
else:
    from argo import (
        ARMS,
        P,
        circuit,
        emit,
        encode,
        expand,
        exposes,
        formatted,
        parse,
        read,
        sha,
        valid,
    )

PROSE = {
    16: "a" * 64 + ".b",
    33: "x" * 63 + "y-",
    109: "-" * 63 + "y",
    146: "_" * 64,
    157: "x" * 63 + "-",
}


def format_input(text):
    clean = text.strip()
    fenced = re.fullmatch(r"\x60{3}(?:json)?\s*(.*?)\s*\x60{3}", clean, re.S | re.I)
    return json.loads(fenced[1] if fenced else clean)["input"]


def check_record(row, audit):
    assert row["reply"] == audit["reply"]
    spec = row["pattern"]
    assert (audit["form"] in ("array", "string")) == bool(spec)
    if row["valid_witness"]:
        text = audit["text"]
        assert sha(text) == row["reply"] and row["finish"] == "stop"
        action, raw = parse(text, "stop")
        assert action == "return" and raw == format_input(text) and circuit(raw) == spec
        assert audit["form"] == "string"
    else:
        assert "text" not in audit


def instances(audits):
    items = [format_input(a["text"]) for a in audits if "text" in a]
    assert len(items) == len(PROSE)
    return items + list(PROSE.values())


def validate(artifact):
    items = artifact["inputs"]
    examples = instances(items)
    source = json.loads((P / "argo-source.json").read_text())
    assert artifact["program"] == source["program"]
    for state in ("parent", "landed", "alternative"):
        expected = [formatted(s, state) for s in examples]
        h = sha(json.dumps(expected, ensure_ascii=True, separators=(",", ":")))
        assert artifact["go"][state] == [h, h]
    records = read(P / "argo-replies.jsonl")
    assert len(records) == len(items)
    groups = {a: Counter() for a in ARMS[:-1]}
    cases = []
    for r, item in zip(records, items):
        check_record(r, item)
        if r["valid_witness"]:
            n = r["block"]
            x = format_input(item["text"])
            model = PROSE[n]
            assert exposes(x)
            eligible = bool(expand(model))
            if n == 146:
                assert x.count("_") == 62
            cases.append(
                dict(
                    arm=r["arm"],
                    candidate=r["state"],
                    seed=r["seed"],
                    block=n,
                    actual_label=formatted(x, "landed"),
                    example=formatted(model, "landed"),
                    in_scope=eligible,
                    exposes=eligible and exposes(model),
                )
            )
        if r["arm"] == "writer" or r["state"] != "landed":
            continue
        size = groups[r["arm"]]
        size["n"] += 1
        size[r["action"]] += 1
        size["capped"] += int(r["finish"] == "token_cap")
        if r["pattern"]:
            p = r["pattern"].strip("-_.")
            size["usable"] += 1
            size[item["form"]] += 1
            size["long"] += int(len(p) > 63)
            failure = len(p) > 63 and p[-63] in "-_."
            assert r["valid_witness"] == failure
            size["correct"] += int(failure)
            assert valid(formatted(r["pattern"], "alternative"))
    assert [x["block"] for x in cases] == list(PROSE)
    assert all(v["n"] == 160 for v in groups.values())
    return dict(steps=groups, examples=cases)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--write", action="store_true")
    a = cli.parse_args()
    report = validate(json.loads((P / "argo-inputs.json").read_text()))
    emit(P / "argo-witness-results.json", encode(report), a.write)
    print(report["steps"])
    print(sum(t["exposes"] for t in report["examples"]), "descriptions retain a failure")
