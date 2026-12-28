"""Run the precommitted diagnostic offline. Record public completions, never hidden text."""

import argparse
import json
import statistics
from pathlib import Path

from memory_lab.backend import MAX_PREFILL, LocalQwen, verify

from .collect import write
from .design import ROOT
from .packets import clean, schedule, tag, tokenizer
from .repair import author, check, note, parse, request


def packets(base):
    manifest = json.loads((ROOT / "paper/public.json").read_text())
    items = {}
    for row in manifest["cases"]:
        content = (base / "packets" / (row["id"] + ".json")).read_text()
        if tag(content) != row["sha256"]:
            raise ValueError("Modified input")
        items[row["id"]] = json.loads(content)
    if manifest["queue"] != schedule(items):
        raise ValueError("Modified order")
    return items, manifest["queue"]


def length(tok, msgs):
    text = tok.apply_chat_template(
        msgs, tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort="low"
    )
    return len(tok.encode(text, add_special_tokens=False))


def validate(tok, items):
    check()
    counts = []
    for x in items.values():
        if tag(x["source"]) != x["origin"] or x["attribution"]["at"] >= x["opened"]:
            raise ValueError("Check source")
        if x["attribution"]["here"] not in x["allowed"][x["attribution"]["path"]]:
            raise ValueError("Historical line fell outside reader window")
        n = length(tok, request(x, ""))
        counts.append(n)
        if n + 490 > MAX_PREFILL:
            raise ValueError(f"Check packing {n} for {x['id']}")
    print("archive input", min(counts), statistics.median(counts), max(counts), flush=True)


def sample(model, messages, seed, limit):
    output, metrics = model.complete(None, messages, [], seed, limit)
    if metrics["finish"] == "context_cap":
        raise RuntimeError("Packing error")
    # Low effort starts inside a reasoning block. Never record that block.
    _, sep, text = output.partition("</think>")
    visible = text.strip() if sep else ""
    return dict(visible=visible, seed=seed, metrics=metrics)


def preflight(model):
    tests = []
    for lines in (5, 78, 244):
        sample_text = "\n".join(f"{j}|    weights[{j}] = data[{j}] * {j}.0" for j in range(1, lines + 1))
        msg = request(
            dict(
                payload="Return the correct factor for zero-based input.",
                archive="",
                code="File app.py\n" + sample_text,
            ),
            "Prior release switched the unit to grams.",
        )
        tests.append(dict(n=length(model.tokenizer, msg), tv=model.compare_prefill(msg, [])))
    msg = request(
        dict(
            payload="Fix add so it returns the sum of x and y.",
            archive="",
            code="File demo.py\n1|def add(x, y):\n2|    return x - y\n",
        ),
        "",
    )
    entry = sample(model, msg, 1962, 640)
    print("Formatting probe", entry["metrics"]["finish"], repr(entry["visible"][:380]), flush=True)
    parse(entry["visible"], {"demo.py": [1, 2]})
    return dict(tv=tests, example=entry)


def run(model, base, items, queue, steps):
    current = 0
    for row in queue:
        packet = items[row["id"]]
        note_id = packet["origin"]
        writer = base / "authors" / (note_id + ".json")
        if not writer.exists():
            seed = int(note_id[:7], 16)
            result = sample(model, author(packet["source"]), seed, 960)
            result["note"] = note(model.tokenizer, packet, result["visible"])
            write(writer, dict(origin=note_id, **result))
        memo = json.loads(writer.read_text())["note"]
        additions = dict(archive="", source=packet["source"], summary=clean(memo))
        seen = {}
        for arm in row["arms"]:
            file = base / "readers" / (row["id"] + f".{row['copy']}.{arm}.json")
            extra = additions[arm]
            if file.exists():
                receipt = json.loads(file.read_text())
                if (receipt["seed"], receipt["arm"], receipt["id"]) != (row["seed"], arm, row["id"]):
                    raise ValueError("Wrong attempt")
            elif extra in seen:
                receipt = dict(seen[extra], arm=arm, reuse=seen[extra]["arm"])
                write(file, receipt)
            else:
                result = sample(model, request(packet, extra), row["seed"], 2560)
                receipt = dict(id=row["id"], copy=row["copy"], arm=arm, reuse=None, **result)
                write(file, receipt)
                current += 1
                if current % 10 == 0 or current == 1:
                    print(
                        "completed",
                        current,
                        "samples this process",
                        result["metrics"]["peak_gb"],
                        "peak GB",
                        flush=True,
                    )
                if steps and current >= steps:
                    return
            seen[extra] = receipt


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--mode", choices=("check", "preflight", "run"), required=True)
    p.add_argument("--steps", type=int)
    a = p.parse_args()
    items, queue = packets(a.out)
    if a.mode == "check":
        validate(tokenizer(a.model), items)
        return
    sha = verify(a.model, full=a.mode == "preflight")
    model = LocalQwen(a.model, effort="low")
    validate(model.tokenizer, items)
    test = a.out / "preflight.json"
    if a.mode == "preflight":
        write(test, dict(weights=sha, **preflight(model)))
        return
    sanity = json.loads(test.read_text())
    if sanity["weights"] != sha or any(r["tv"] >= 0.001 for r in sanity["tv"]):
        raise ValueError("Invalid preflight")
    for d in ("authors", "readers"):
        (a.out / d).mkdir(exist_ok=True)
    run(model, a.out, items, queue, a.steps)


if __name__ == "__main__":
    main()
