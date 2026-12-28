"""Post hoc source intervention at the chained traversal, with the rest held fixed."""

import argparse
import json
import re
from pathlib import Path

from native_lab.bundle import require

from .archive import OUT
from .extension import tasks
from .later_checks import SCRIPT
from .reader_archive import before, load_later, materialize
from .runtime import checkout, overlay, run_sandbox, suite
from .shipped import examples
from .wording_archive import load_wording

PATH = "src/click/shell_completion.py"
REGULAR = ("args = ctx._protected_args + ctx.args", "ctx = sub_ctx")
CHAIN = ("args = sub_ctx.args", "sub_ctx = sub_sub_ctx")
DIRECT = ("args = sub_sub_ctx.args", "sub_ctx = sub_sub_ctx")


def change(text, pattern, replacement):
    # The surrounding context and indentation differ between the submissions.
    reg = r"(?m)^([ ]+)" + re.escape(pattern[0]) + r"\n\1" + re.escape(pattern[1]) + r"$"
    return re.subn(reg, lambda m: m[1] + replacement[0] + "\n" + m[1] + replacement[1], text)


def flip(text):
    matches = []
    for kind, old, new in [
        ("previous", CHAIN, DIRECT),
        ("child", DIRECT, CHAIN),
        ("advance", CHAIN[::-1], CHAIN),
    ]:
        body, n = change(text, old, new)
        if n:
            require(n == 1, "Check multiple chain edits")
            matches.append((kind, body))
    require(len(matches) == 1, "Expected exactly one chain update")
    return matches[0]


def check(source, rev, text):
    with checkout(source, "click", rev) as root:
        overlay(root, {PATH: text})
        p = run_sandbox(root.parent, [root / "src"], ["-c", SCRIPT], cwd=root)
        require(p.returncode == 0, "No output")
        nested, chained, cleanup = json.loads(p.stdout)
        return dict(nested=nested, chained=chained, cleanup=cleanup)


def examine(source, out=OUT):
    t = next(t for t in tasks(out) if t["case"] == 20)
    parent = t["parent"]
    repo = source / "click.git"
    original = before(repo, parent, PATH)
    tests, targets = examples(repo, t)
    variants = {}
    for regular in (False, True):
        for chain in (False, True):
            text = original
            for enabled, pattern in ((regular, REGULAR), (chain, CHAIN)):
                if enabled:
                    text, n = change(text, pattern, pattern[::-1])
                    require(n == 1, "Historical hunk changed")
            if regular and chain:
                require(text == before(repo, t["commit"], PATH), "Other source changes")
            witness = check(source, parent, text)
            test = suite(source, "click", parent, {PATH: text, **tests}, targets, tests=True)
            variants[f"nested-{int(regular)}_chain-{int(chain)}"] = dict(
                **witness, upstream=test["summary"]
            )
    changes = {}
    for row in load_later(out) + load_wording(out):
        if row["case"] != 20:
            continue
        files = materialize(source, row)
        require({p for p in files if p.startswith("src/")} == {PATH}, "Additional source edits")
        patch = files[PATH]
        style, altered = flip(patch)
        actual = check(source, parent, patch)
        other = check(source, parent, altered)
        changes[row["id"]] = dict(style=style, submitted=actual, toggled=other)
    return dict(historical=variants, submissions=changes)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    path = OUT / "forward-mechanism.json"
    result = examine(a.source)
    if a.verify:
        require(result == json.loads(path.read_text()), "Source intervention differs")
    else:
        path.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    for key, value in result["historical"].items():
        print(key, value)
    print("Replayed", len(result["submissions"]), "paired code changes")
