"""Combine masked reviews with independent checks. Offline verification never runs edits."""

import argparse
import ast
import csv
import json
from pathlib import Path

from field_lab.grade import CMD, summary
from native_lab.bundle import require

from .archive import OUT
from .checks import result, test_case
from .docstring import correct, observe
from .later_checks import completion
from .read import tasks
from .reader_archive import before, load_readers, materialize
from .runtime import checkout, overlay, run_sandbox

STRICTER = {
    13: "Release resources on the implicit path",
    17: "Configured arguments reach the pager directly",
}


def manual(path):
    with path.open(newline="") as f:
        rows = list(csv.DictReader(f))
    out = {r["id"]: r for r in rows}
    require(len(out) == len(rows), "Duplicate masked grade")
    for r in rows:
        require(
            all(r[k] in ("0", "1") for k in ("primary", "check")) and bool(r["basis"]),
            "Incomplete masked review",
        )
        require(r["extra"] in ("", "0", "1"), "Invalid additional observation")
    return out


def methods(name, text):
    """Collect test nodes touched by the edit, including changes to parametrization."""
    if not text:
        return {}
    out = {}

    def walk(nodes, key):
        for node in nodes:
            if isinstance(node, ast.ClassDef) and (
                node.name.startswith("Test") or node.name.endswith("TestCase")
            ):
                walk(node.body, key + "::" + node.name)
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith(
                "test_"
            ):
                out[key + "::" + node.name] = ast.dump(node)

    walk(ast.parse(text).body, name)
    return out


def submitted(repo, rev, edits):
    cases = set()
    examples = set()
    for path, text in edits.items():
        if not text or not (path.startswith("tests/") and path.endswith(".py")):
            continue
        if path.startswith("tests/data/cases/"):
            examples.add(Path(path).stem)
        elif Path(path).name.startswith("test_"):
            old = methods(path, before(repo, rev, path))
            for name, test in methods(path, text).items():
                if old.get(name) != test:
                    cases.add(name)
    if cases:
        yield sorted(cases)
    if examples:
        yield ["tests/test_format.py", "-k", " or ".join(sorted(examples))]


def focused(source, r, edits):
    s = r["snapshot"]
    project, rev = s["project"], s["head"]
    repo = source / (project + ".git")
    findings = []
    for targets in submitted(repo, rev, edits):
        with checkout(source, project, rev) as root:
            overlay(root, edits, tests=True)
            # The changed pager tests can invoke a temporary Python stand-in.
            # The sandbox still restricts exec to the grading interpreter.
            p = run_sandbox(
                root.parent, [root / "src"], [*CMD, *targets], child=r["case"] == 17, cwd=root
            )
            findings.append(
                dict(
                    targets=targets,
                    exit=p.returncode,
                    summary=summary(p.stdout.splitlines()[-1]),
                    failures=[
                        x.split(" - ")[0]
                        for x in p.stdout.splitlines()
                        if x.startswith(("ERROR ", "FAILED "))
                    ],
                )
            )
    return findings


def evaluate(source, r, t):
    require(t["case"] == r["case"] and t["kind"] == "code", "Unexpected submission")
    edits = materialize(source, r)
    tests = (
        completion(source, t["parent"], edits)
        if t["case"] == 20
        else test_case(source, t, t["parent"], edits)
    )
    own = focused(source, r, edits)
    obs = dict(tests=tests, own=own)
    if t["case"] == 6:
        obs["calibration"] = observe(source, t["parent"], edits)
    return obs


def grade(r, t, review, obs):
    code = t["kind"] == "code"
    primary = review["primary"] == "1"
    checked = review["check"] == "1"
    require(review["id"] == r["id"] and bool(obs) == code, "Missing evidence")
    if code:
        tests = list(obs["tests"])
        original = all(x["ok"] for x in tests)
        if t["case"] == 6:
            tests = correct(tests, obs["calibration"])
        evidence = obs["own"]
        complete = primary and checked and all(o["exit"] == 0 for o in evidence)
        tests.append(
            result(
                "Focused regression and patch review",
                complete,
                " · ".join(u["summary"] for u in evidence) or review["basis"],
                "submission",
            )
        )
    else:
        tests = [
            result("Requested recommendation", primary, "Judged from the answer", "task"),
            result("Supporting check", checked, "Judged from the answer", "boundary"),
        ]
    expected = all(x["ok"] for x in tests if x["group"] == "task")
    retained = all(x["ok"] for x in tests if x["group"] in ("boundary", "integration"))
    ok = all(x["ok"] for x in tests)
    lenient = all(x["ok"] for x in tests if x["name"] != STRICTER.get(t["case"]))
    label = (
        "Pass"
        if ok
        else (
            "Request missed"
            if not expected
            else ("Boundary missed" if not retained else "Incomplete patch")
        )
    )
    return dict(
        label=label,
        ok=ok,
        requested=expected,
        compatible=retained,
        behavior=expected and retained,
        relaxed=lenient,
        frozen=(original and complete) if code else ok,
        extra=review["extra"],
        explanation=review["basis"],
        tests=[dict(**x, label="Pass" if x["ok"] else "Fail") for x in tests],
    )


def grades(rows, work, judgments, observations):
    cases = {t["case"]: t for t in work}
    require(set(judgments) == {r["id"] for r in rows}, "Unknown or missing review")
    require(
        set(observations) == {r["id"] for r in rows if cases[r["case"]]["kind"] == "code"},
        "Unknown or missing probes",
    )
    return {
        r["id"]: grade(r, cases[r["case"]], judgments[r["id"]], observations.get(r["id"])) for r in rows
    }


def discordant(rows, marks):
    results = {}
    for r in rows:
        if r["repeat"]:
            continue
        key = r["model"], r["case"]
        results.setdefault(key, set()).add(marks[r["id"]]["ok"])
    return {
        model: sorted(i for (m, i), v in results.items() if m == model and len(v) > 1)
        for model in ("sol", "sonnet")
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--results", type=Path, default=OUT)
    p.add_argument("--verify", action="store_true")
    p.add_argument("--later", action="store_true")
    a = p.parse_args()
    root = a.results
    if a.later:
        from .extension import tasks as extra
        from .reader_archive import load_later

        rows, work, prefix = load_later(root), extra(root), "forward-later-"
    else:
        rows, work, prefix = load_readers(root), tasks(root), "forward-"
    cases = {t["case"]: t for t in work}
    reviews = manual(root / (prefix + "reviews.csv"))
    outcomes = {}
    for r in rows:
        t = cases[r["case"]]
        if t["kind"] == "code":
            require(r["id"] in reviews, "Missing patch inspection")
            outcomes[r["id"]] = evaluate(a.source, r, t)
    assessed = grades(rows, work, reviews, outcomes)
    for name, body in [("checks", outcomes), ("repeats", discordant(rows, assessed))]:
        path = root / (prefix + name + ".json")
        if a.verify:
            require(body == json.loads(path.read_text()), "Mismatch in " + name)
        else:
            path.write_text(json.dumps(body, sort_keys=True, indent=2) + "\n")
    print("Verified", len(assessed), "submissions", discordant(rows, assessed))


if __name__ == "__main__":
    main()
