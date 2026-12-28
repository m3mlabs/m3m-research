"""Publish format indicators and only the five successful public-case input strings."""

import argparse
import json
from pathlib import Path

from review.argo import P, circuit, parse, read, sha
from review.witnesses import format_input, instances, validate

from .argo_case import compile_and_check, inspect_source
from .score import get, stable


def build(folder):
    items = []
    for row in read(P / "argo-replies.jsonl"):
        f = f"{row['block']:03d}-{row['sequence']:02d}.json"
        text = get(folder / "argo/reviews" / f)["visible"]
        assert sha(text) == row["reply"]
        action, raw = parse(text, row["finish"])
        assert action == row["action"] and (circuit(raw) if raw else "") == row["pattern"]
        item = dict(reply=row["reply"], form="")
        if row["pattern"]:
            value = format_input(text)
            assert isinstance(value, (list, str))
            item["form"] = "array" if isinstance(value, list) else "string"
        if row["valid_witness"]:
            assert len(json.loads(text)) == 2 and action == "return" and len(text) < 260
            item["text"] = text
        items.append(item)
    helpers, _ = inspect_source()
    envelope = dict(inputs=items, **compile_and_check(helpers, instances(items)))
    validate(envelope)
    stable(P / "argo-inputs.json", json.dumps(envelope, indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--root", required=True, type=Path)
    build(cli.parse_args().root.resolve())
