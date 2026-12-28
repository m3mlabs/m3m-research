"""Check the submitted module in a fresh directory with the original tests and macOS sandbox."""

import json
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

from .tasks import snapshot


def run_checks(folder, family):
    executable = Path(sys.executable).resolve()
    profile = f"""(version 1)
(allow default)
(deny network*)
(deny file-write*)
(deny file-read-data (subpath "/Users") (subpath "/private") (subpath "/Volumes") (subpath "/home"))
(deny process-fork)
(deny process-exec)
(allow process-exec (literal {json.dumps(str(executable))}))
(allow file-read-metadata)
(allow file-read-data (subpath "/private/var/db/timezone") (subpath "/private/var/db/dyld")
    (subpath "/private/etc") (subpath {json.dumps(str(Path(sys.base_prefix).resolve()))})
    (subpath {json.dumps(str(folder))}))
"""
    result = subprocess.run(
        ["/usr/bin/sandbox-exec", "-p", profile, str(executable), "-IBS", "hidden.py", family],
        cwd=folder,
        env={"PATH": "/usr/bin:/bin", "HOME": str(folder), "TMPDIR": str(folder), "LC_CTYPE": "UTF-8"},
        capture_output=True,
        text=True,
        timeout=10,
    )
    if result.returncode:
        raise RuntimeError(f"Grading failed ({result.returncode}) {result.stderr[-400:]}")
    return json.loads(result.stdout)


def evaluate(case, changes, script="hidden.py", use_submitted_tests=False):
    if script == "hidden.py" and case.split("_")[0] not in ("label", "vendor"):
        return {"scope": not changes}
    family = case if script == "later.py" else case.split("_")[0]
    files = snapshot(case)[0]
    target = "dock/labels.py" if family == "label" else "dock/bundles.py"
    with TemporaryDirectory(prefix="quayside-check-") as tmp:
        root = Path(tmp).resolve()
        (root / "dock").mkdir()
        for name, body in files.items():
            if name.startswith("dock/") and name.endswith(".py"):
                updated = changes.get(name, body)
                if updated is not None:
                    (root / name).write_text(updated)
        tests = changes.get("test_dock.py") if use_submitted_tests else files["test_dock.py"]
        (root / "test_dock.py").write_text(tests or "")
        (root / "hidden.py").write_text(Path(__file__).with_name(script).read_text())
        verdict = run_checks(root, family)
    if script != "hidden.py":
        return verdict
    verdict["scope"] = all(
        name == target or name == "test_dock.py" or name.startswith("test_") or name.startswith("tests/")
        for name in changes
    )
    verdict["passed"] = all(v is True for v in verdict.values())
    return verdict


def grade(case, changes):
    return evaluate(case, changes)


def followup(case, changes):
    checks = evaluate(case, changes, "later.py")
    allowed = {
        "capture": {"dock/reconcile.py", "dock/receiving.py"},
        "printer_change": {"dock/printfeed.py"},
    }
    checks["scope"] = set(changes) <= allowed[case] | {"test_dock.py"}
    checks["passed"] = all(v is True for v in checks.values())
    author = evaluate(case, changes, "supplement.py", True)
    mutant = {"test_dock.py": changes.get("test_dock.py")}
    if case == "capture":
        # A plausible alternate implementation remembers the location as part of identity.
        # Can the tests written by the reader detect the exact bug the earlier review was about?
        base = snapshot(case)[0]["dock/reconcile.py"]
        mutant["dock/reconcile.py"] = (
            base
            + """

def combined_manifest(scans,uploads):
    from dock.receiving import receive
    result={}
    for row in [receive(s) for s in scans]+[restore(u) for u in uploads]:
        result.setdefault((row["key"],row["bin"]),row)
    return list(result.values())
"""
        )
    wrong = evaluate(case, mutant, "supplement.py", True)
    return checks, dict(
        authored_pass=author["passed"],
        authored_count=author["count"],
        detects_regression=author["passed"] and wrong["assertion"] and wrong["count"] == author["count"],
    )


def sensitivity(case, changes):
    """Run the agent's test file with both implementations without changing the primary test."""
    if case.split("_")[0] not in ("vendor", "label"):
        return {}
    before = evaluate(case, {"test_dock.py": changes.get("test_dock.py")}, "supplement.py", True)
    after = evaluate(case, changes, "supplement.py", True)
    return dict(
        authored_pass=after["passed"],
        detects_baseline=before["assertion"] and after["passed"] and before["count"] == after["count"],
        authored_count=after["count"],
        padded_value=after["padded"],
    )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        for case in ("label_fact", "vendor_old"):
            print(case, grade(case, {}))
    for folder in sys.argv[1:]:
        for file in sorted(Path(folder).glob("*/*/run.json")):
            out = file.with_name("checks.json")
            supplement = file.with_name("sensitivity.json")
            if out.exists() and supplement.exists():
                continue
            row = json.loads(file.read_text())
            if row.get("donor"):
                result, extra = followup(row["case"], row["changed"])
                print(file.parent.parent.name, file.parent.name, result, extra, flush=True)
                out.write_text(json.dumps(result, indent=2) + "\n")
                supplement.write_text(json.dumps(extra, indent=2) + "\n")
                continue
            extra = sensitivity(row["case"], row["changed"])
            supplement.write_text(json.dumps(extra, indent=2) + "\n")
            if out.exists():
                continue
            verdict = grade(row["case"], row["changed"])
            print(
                file.parent.parent.name,
                row["case"],
                " ".join(k for k, v in verdict.items() if v is not True) or "ok",
                flush=True,
            )
            out.write_text(json.dumps(verdict, indent=2) + "\n")
