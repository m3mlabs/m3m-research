"""Expose the actual earlier release text against rated distinctions, without field outcomes."""

import argparse
import json
from functools import cache
from pathlib import Path

from field_lab.history import digest
from replay_lab.sources import RAW
from review.field_chain import entries, precision

from .design import ROOT
from .field import pointer
from .real import population
from .score import lines


@cache
def documents(name):
    return json.loads((RAW / "events" / (name.replace("/", "__") + ".json")).read_text())


def create(folder):
    cases = population()
    folder.mkdir(exist_ok=True, parents=True)
    out = []
    for i, row in enumerate(entries(), 1):
        text = ""
        if row["pointer"]:
            text, _ = pointer(cases[row["earlier"]], documents(row["project"]))
            assert digest(text.encode()) == row["pointer"]
        out.append(
            dict(
                id=row["id"],
                earlier=row["earlier"],
                number=i,
                claim=row["interpretation"],
                label=row["assessment"],
                text=text,
                pointer=row["pointer"],
            )
        )
    lines(folder / "earlier.jsonl", out)
    print(len(out), "eligible decisions")


def show(folder, ids):
    values = [json.loads(z) for z in (folder / "earlier.jsonl").read_text().splitlines()]
    assert len(values) == len(entries())
    for i in ids:
        r = values[i - 1]
        assert r["number"] == i
        if r["pointer"]:
            assert digest(r["text"].encode()) == r["pointer"]
        print(i, r["earlier"], "->", r["id"].rsplit("-", 1)[-1], r["label"], r["claim"])
        print(
            r["text"]
            .split(" addressed ")[-1]
            .removesuffix(
                " before changing that behavior. Verify whether it still applies to the current code."
            )
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["prepare", "show", "progress"])
    parser.add_argument("ids", nargs="*", type=int)
    parser.add_argument("--folder", type=Path, default=ROOT.parent / "inspection-docs")
    opts = parser.parse_args()
    if opts.action == "prepare":
        create(opts.folder)
    elif opts.action == "show":
        show(opts.folder, opts.ids)
    else:
        print(len(precision(False)), "of", len(entries()))
