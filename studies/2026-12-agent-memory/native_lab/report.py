"""Render a self-contained comparison, including the evidence behind each cell."""

import argparse
import json
from pathlib import Path

from .bundle import FILES, read, scored, validate
from .measure import added, signals, target


def render(bundle):
    validate(bundle)
    items = []
    for row in scored(bundle):
        for event in row["tools"]:
            event["tags"] = signals(row, event)
        row["focus"] = target(row)
        row["additions"] = added(row)
        row.pop("changed")
        items.append(row)
    source = Path(__file__).resolve().parents[1] / "templates" / "native.html"
    data = json.dumps(items, ensure_ascii=False, separators=(",", ":")).replace("<", r"\u003c")
    return source.read_text().replace("__EVIDENCE__", data)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=FILES)
    args = p.parse_args()
    document = render(read(args.out / "native.zip"))
    (args.out / "native.html").write_text(document)
