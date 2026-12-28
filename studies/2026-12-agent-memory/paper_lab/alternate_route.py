"""Explain all five passing rollbacks. This is a post hoc diagnostic on historical code."""

import argparse
from pathlib import Path

from field_lab.history import git

from .adjudicate import identifier
from .after_execute import execute
from .after_plan import source
from .after_run import runner
from .effects import DEST, data, lines_of
from .packets import tag
from .real import population
from .represent import historical_files
from .score import lines
from .survival import check_env

CHANGE = "fc9acc8f1b31b4a1d7e8a3736efd4fb09d0b8bba"
PATH = "sympy/series/limits.py"
GUARD = "sign_flag = isinstance(expr, sign)"


def schedule(items):
    rows = [v for v in data("after-pairs") if v["undo"] == "pass"]
    assert len(rows) == 5 and {v["number"] for v in rows} == {"17"}
    older = items[rows[0]["earlier"]]
    repo = older["mirror"]
    before = git(repo, "rev-parse", CHANGE + "^1").decode().strip()
    yield "parent", older, before, {}
    yield "child", older, CHANGE, {}
    for row in rows:
        item = items[row["id"]]
        assert item["mirror"] == repo and item["environment"] == older["environment"]
        _, _, body = historical_files(item)
        assert PATH not in body
        yield row["id"], item, row["base"], body


def diagnose(parent):
    check_env(parent)
    items = population()
    base = next(r for r in lines_of("after-frame") if r.get("number") == 17)
    old, _, _ = historical_files(items[base["id"]])
    patch = "".join(old.values())
    assert tag(patch) == base["forward"] and tag(source(17)) == base["probe"]
    assert list(old) == ["sympy/functions/elementary/complexes.py"]
    for label, item, rev, files in schedule(items):
        args = runner(parent, item, rev)
        text = git(item["mirror"], "show", rev + ":" + PATH).decode()
        assert text.count(GUARD) == int(label != "parent")
        for bypass in range(1 + int(label != "parent")):
            changed = dict(files)
            if bypass:
                changed[PATH] = text.replace(GUARD, "sign_flag = False")
            for rollback in (0, 1):
                tests = [
                    execute(args, item, changed, 17, reverse=patch if rollback else "")["status"]
                    for j in range(2)
                ]
                print(label, bypass, rollback, tests, flush=True)
                yield dict(
                    label=label,
                    head=rev,
                    probe=base["probe"],
                    rollback=rollback,
                    bypass=bypass,
                    forward=tag(patch),
                    source=tag(text),
                    edited=tag(changed[PATH]) if bypass else "",
                    control=identifier(files),
                    variant=identifier(changed),
                    results=tests,
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    out = list(diagnose(p.parse_args().root.resolve()))
    assert len(out) == 26
    lines(DEST / "alternate-route.jsonl", out)
