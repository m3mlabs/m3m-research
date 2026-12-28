"""Independent behavioral scoring, calibrated on both sides of every historical task."""

import argparse
import json
import shutil
from pathlib import Path

from native_lab.bundle import require

from .archive import OUT
from .read import tasks
from .runtime import checkout, overlay, run_sandbox, suite
from .setup import sample

# Tests that are meant to change are not run as constraints against unmodified
# expectations. Only 06 needs the submitted test file for its integration check.
FOCUS = {
    3: ["tests/test_ipynb.py", "-k", "magic or comment"],
    4: ["tests/test_format.py", "-k", "nested_stub"],
    5: ["tests/test_format.py", "-k", "fmtskip"],
    6: ["tests/test_black.py::TestCaching::test_cache_key"],
    8: ["tests/test_black.py::TestASTSafety"],
    13: ["tests/test_context.py", "-k", "close or state_leaks or eager"],
    15: ["tests/test_options.py", "-k", "show_default or default_help or intrange"],
    17: ["tests/test_utils.py", "-k", "prompt or short_help"],
}


def result(name, ok, summary, group="integration"):
    return dict(name=name, ok=ok, summary=summary, group=group)


def test_case(source, t, rev, changes):
    project = sample()[t["case"]]["project"]
    i = t["case"]
    with checkout(source, project, rev) as root:
        overlay(root, changes)
        for file in ("isolated", "black_probes", "click_probes"):
            shutil.copyfile(Path(__file__).with_name(file + ".py"), root.parent / (file + ".py"))
        p = run_sandbox(root.parent, [root / "src"], [str(root.parent / "isolated.py"), str(i)], cwd=root)
        require(p.returncode == 0, "Probe runner failed")
        findings = json.loads(p.stdout)
        if i == 6:
            path = "src/black/resources/black.schema.json"
            raw = changes[path] if path in changes else (root / path).read_text()
            try:
                schema = json.dumps(json.loads(raw))
                valid = all(
                    s not in schema
                    for s in ("hex_codes_in_unicode_sequences", "docstring_check_for_newline")
                )
                valid = valid and "string_processing" in schema
            except (ValueError, TypeError):
                valid = False
            findings.append(
                result(
                    "CLI feature schema",
                    valid,
                    "Surviving flags only" if valid else "Stale or missing feature list",
                    "boundary",
                )
            )
    # Isolate the agent's tests from behavioral evidence. Any test used below
    # belongs to the dated parent except cache_key, itself a requested consumer.
    context = suite(source, project, rev, changes, FOCUS[i], tests=i == 6)
    findings.append(result("Focused project tests", context["exit"] == 0, context["summary"]))
    return findings


def reference(source):
    items = {}
    for t in tasks():
        if t["kind"] != "code":
            continue
        arms = {}
        for key in ["parent", "commit"]:
            scores = test_case(source, t, t[key], {})
            arms[key] = scores
            print(
                t["case"],
                key,
                [s["name"] for s in scores if not s["ok"]],
                scores[-1]["summary"],
                flush=True,
            )
        items[str(t["case"])] = arms
    return items


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--results", type=Path, default=OUT)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    data = reference(a.source)
    target = a.results / "forward-reference.json"
    if a.verify:
        require(json.loads(target.read_text()) == data, "Changed calibration")
    else:
        target.write_text(json.dumps(data, indent=2) + "\n")


if __name__ == "__main__":
    main()
