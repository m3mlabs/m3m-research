"""Post hoc checks against the regression examples that maintainers actually merged.

Hold the tests constant. Run the relevant upstream examples against the old
implementation, the shipped one and every submitted production patch. Do not
mix in agent tests. The real-terminal pager test is outside the execution
policy of the grading environment and is excluded, not counted as a pass.
"""

import argparse
import json
from pathlib import Path

from field_lab.history import git
from native_lab.bundle import require

from .archive import OUT
from .assess import methods
from .extension import tasks as more
from .read import tasks
from .reader_archive import before, load_later, load_readers, materialize
from .runtime import suite
from .setup import sample
from .wording_archive import load_wording

FILES = {
    3: "test_ipynb",
    8: "test_black",
    13: "test_commands",
    15: "test_options",
    20: "test_shell_completion",
}
CASES = {4: ["nested_stub"], 5: ["fmtskip9"], 6: ["docstring_newline", "format_unicode_escape_seq"]}


def examples(repo, t):
    i = t["case"]

    def source(name):
        return git(repo, "show", t["commit"] + ":" + name).decode()

    if i in FILES:
        path = "tests/" + FILES[i] + ".py"
        final = source(path)
        original = methods(path, before(repo, t["parent"], path))
        targets = [n for n, body in methods(path, final).items() if body != original.get(n)]
        require(targets, "No changed tests")
        return {path: final}, [path] if i == 20 else targets
    fixtures = {}
    for name in CASES[i]:
        path = f"tests/data/cases/{name}.py"
        fixtures[path] = source(path)
    if i == 6:
        # Drop the two old preview-only names so that only the stable
        # examples are collected at the parent too.
        for stem in ["docstring_newline_preview", "preview_format_unicode_escape_seq"]:
            fixtures[f"tests/data/cases/{stem}.py"] = None
    return fixtures, ["tests/test_format.py", "-k", " or ".join(CASES[i])]


def run(source):
    records = load_readers() + load_later() + load_wording()
    answers = {}
    for t in tasks() + more():
        i = t["case"]
        if t["kind"] != "code" or i == 17:
            continue
        project = sample()[i]["project"]
        tests, targets = examples(source / (project + ".git"), t)

        def evaluate(rev, changes):
            production = {k: v for k, v in changes.items() if k.startswith("src/")}
            test_files = tests if rev == t["parent"] else {}
            return suite(source, project, rev, {**production, **test_files}, targets, tests=True)

        fixed = {k: evaluate(t[k], {}) for k in ("parent", "commit")}
        require(fixed["commit"]["exit"] == 0, "Historical example did not pass " + str(i))
        result = {}
        for r in records:
            if r["case"] == i:
                result[r["id"]] = evaluate(t["parent"], materialize(source, r))
        print(
            i,
            fixed["parent"]["summary"],
            fixed["commit"]["summary"],
            sum(o["exit"] == 0 for o in result.values()),
            "of",
            len(result),
            flush=True,
        )
        answers[str(i)] = dict(
            targets=targets, files=sorted(k for k, v in tests.items() if v), **fixed, proposals=result
        )
    return answers


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    observed = run(args.source)
    path = OUT / "forward-shipped.json"
    if args.verify:
        require(observed == json.loads(path.read_text()), "Changed historical test results")
    else:
        path.write_text(json.dumps(observed, indent=2, sort_keys=True) + "\n")
