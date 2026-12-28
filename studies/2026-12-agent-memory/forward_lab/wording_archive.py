"""Validate the same-anchor comparison without opening any native client."""

import argparse
import json
from pathlib import Path

from field_lab.archive import PRIVATE
from field_lab.history import digest, git
from native_lab.bundle import encode, read, require, write

from .archive import OUT, load
from .assess import evaluate, grades, manual
from .read import origins, target
from .reader_archive import export, extra, packet, verify_row
from .setup import ROOT
from .wording import CASE, MODELS, check, order

NAME = "forward-wording.zip"


def verify(rows, out, history=False):
    mapping = origins(load(out))
    tasks, calendar = extra(out)
    assigned = {r["case"]: r for r in tasks}
    expected = [(m, k, p, a) for m in MODELS for k, p, a in order(m)]
    require(
        len({r["id"] for r in rows}) == len(rows) and not PRIVATE.search(encode(rows).decode()),
        "Invalid archive",
    )
    known = {}
    for r, (model, k, pos, arm) in zip(rows, expected, strict=True):
        require(
            (r["case"], r["model"], r["repeat"], r["order"], r["arm"]) == (CASE, model, k, pos, arm),
            "Bad sequence",
        )
        check(mapping, arm, r["initial"])
        if arm != "omit":
            item = mapping[CASE, "asked"]
            pair = mapping.setdefault((CASE, arm), dict(after=r["initial"], snapshot=item["snapshot"]))
            require(pair["after"] == r["initial"], "Condition changed")
        verify_row(r, assigned, mapping, calendar, range(3))
        if history:
            for name, value in r["fingerprint"].items():
                if name.endswith((".py", ".json", ".md")):
                    if name not in known:
                        known[name] = digest(git(ROOT, "show", "a74510f:" + name))
                    require(value == known[name], "Wording collector changed")
    return rows


def load_wording(out=OUT, history=False):
    return verify(read(out / NAME)["rows"], out, history)


def gather(raw, source):
    for model in MODELS:
        for k, _, arm in order(model):
            path = target(raw / "wording" / "extension", model, k, CASE, arm)
            if (path / "result.json").is_file():
                yield export(path, source)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--results", type=Path, default=OUT)
    p.add_argument("--raw", type=Path)
    p.add_argument("--packet", type=Path)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    out = a.results
    work, _ = extra(out)
    t = next(x for x in work if x["case"] == CASE)
    if a.raw:
        rows = list(gather(a.raw, a.source))
        if a.packet:
            a.packet.write_text(json.dumps(packet(rows, work), indent=2, ensure_ascii=False) + "\n")
        else:
            write(out / NAME, dict(rows=verify(rows, out)))
            require(load_wording(out) == rows, "Bad roundtrip")
        print(len(rows), "wording sessions")
        return
    reviews = manual(out / "forward-wording-reviews.csv")
    rows = load_wording(out)
    require({r["id"] for r in rows} == set(reviews), "Inspect all submitted patches first")
    obs = {r["id"]: evaluate(a.source, r, t) for r in rows}
    grades(rows, [t], reviews, obs)
    path = out / "forward-wording-checks.json"
    if a.verify:
        require(json.loads(path.read_text()) == obs, "Check changed")
    else:
        path.write_text(json.dumps(obs, indent=2, sort_keys=True) + "\n")
    print("Graded", len(obs), "runs of one task")


if __name__ == "__main__":
    main()
