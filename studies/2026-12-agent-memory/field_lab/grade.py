"""Run fixed historical checks separately from the agent's own tests, on macOS."""

import argparse
import ast
import difflib
import io
import json
import re
import tarfile
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

from .assess import keycode, load, require
from .cases import HISTORIES
from .history import digest, git, show
from .implement import generated
from .witness import SKIP, WORKER, extract, run_sandbox

STOP = """
from pathlib import Path
import pytest

@pytest.fixture(scope="session", autouse=True)
def resource():
    yield
    pytest.fail("finalizer_marker")

def test_first():
    pytest.fail("body_marker")

def test_not_run():
    Path("sentinel").write_text("ran")
"""

FIXTURE = """
import pytest
import unittest

@pytest.fixture
def inventory():
    raise unittest.SkipTest("unavailable")

def test_sync(inventory):
    assert False
"""

FOCUS = {"worker": "testing/test_runner.py", "skip": "testing/test_unittest.py"}
CMD = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short"]
ADAPTER = "src/_pytest/unittest.py"


def safe(name, base):
    path = base / name
    require(not Path(name).is_absolute() and ".." not in Path(name).parts, "Unsafe name")
    require(path.resolve() == path and path.is_relative_to(base), "Unsafe tree")
    return path


def apply(base, changes, *, tests=False):
    for name, text in changes.items():
        p = safe(name, base)
        if name.startswith("changelog/"):
            continue
        require(name.startswith(("src/", "testing/")) and name.endswith(".py"), name)
        if name.startswith("testing/") != tests:
            continue
        if text is None:
            p.unlink()
        else:
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(text)


def xml_check(root, result):
    path = root / "report.xml"
    # pytest writes separate cases for a failed call and a failed teardown.
    items = ET.parse(path).findall(".//testcase") if path.exists() else []

    def matches(tag, marker):
        return any(
            c.get("name") == "test_first"
            and any(marker in (v.get("message", "") + (v.text or "")) for v in c.findall(tag))
            for c in items
        )

    check = dict(
        exit=result.returncode,
        failure=matches("failure", "body_marker"),
        error=matches("error", "finalizer_marker"),
        stopped=not (root / "sentinel").exists(),
    )
    check["ok"] = check["exit"] == 1 and check["failure"] and check["error"] and check["stopped"]
    return check


def visits(root, result):
    log = root / "visits.txt"
    entries = [s.split() for s in log.read_text().splitlines()] if log.exists() else []
    events = [s[1] for s in entries]
    failed = "1 failed" in result.stdout and "INTERNALERROR" not in result.stdout
    single = len({s[0] for s in entries}) == 1
    once = (
        events[:2] == ["start", "0"]
        and events[-1:] == ["stop"]
        and all(x.isdigit() for x in events[1:-1])
    )
    return dict(events=events, failed=failed, single=single, ok=single and failed and once)


def skip_results(result):
    # Run the same two tests as the original witness, in their declared order.
    # Disaggregate them for the diagnostic where a change could fix just one.
    status = re.search(r"^([EsF.])([EsF.])\s", result.stdout, re.M)
    require(bool(status), result.stdout[-500:])
    labels = {"s": "skip", "E": "error", "F": "failure", ".": "pass"}
    setup, plain = (labels[code] for code in status.groups())
    return dict(
        summary=summary(result.stdout.splitlines()[-1]),
        setup=setup,
        plain=plain,
        ok=result.returncode == 0 and setup == plain == "skip",
    )


def hidden(source, key, ref, edits, probe):
    with tempfile.TemporaryDirectory(prefix="public-hidden-") as folder:
        root = Path(folder).resolve()
        src = extract(source / "pytest.git", ref, root)
        (src / "_pytest/_version.py").write_text(generated(key))
        apply(root, edits)
        examples = dict(skip=SKIP, worker=WORKER, stop=STOP, fixture=FIXTURE)
        (root / "test_example.py").write_text(examples[probe])
        paths = [src]
        cmd = [*CMD, "test_example.py"]
        if probe == "worker":
            other = extract(source / "pytest-xdist.git", HISTORIES[key].plugin[1], root / "plugin")
            (other / "xdist/_version.py").write_text("version = '3.5.0'\n")
            paths.append(other)
            cmd += ["-p", "xdist.plugin", "-n", "1", "--maxfail=1"]
        if probe == "stop":
            cmd += ["--maxfail=1", "--junitxml=report.xml"]
        result = run_sandbox(root, paths, cmd, probe == "worker")
        if probe == "worker":
            return visits(root, result)
        if probe == "stop":
            return xml_check(root, result)
        if probe == "fixture":
            counts = summary(result.stdout.splitlines()[-1])
            require(counts in ("1 error", "1 skipped"), result.stdout[-400:])
            return dict(summary=counts, ok=counts == "1 skipped" and result.returncode == 0)
        return skip_results(result)


def summary(line):
    return re.sub(r" in [\d.]+s.*$", "", line.strip()).strip("= ")


def suite(source, key, ref, edits, *, tests=False, modules=None):
    with tempfile.TemporaryDirectory(prefix="public-suite-") as folder:
        # pytester's inner projects must not inherit the historical project's
        # own pyproject.toml (in particular its warnings-as-errors policy).
        scratch = Path(folder).resolve()
        root = scratch / "project"
        root.mkdir()
        data = git(source / "pytest.git", "archive", "--format=tar", ref)
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(root, filter="data")
        src = root / "src"
        (src / "_pytest/_version.py").write_text(generated(key))
        apply(root, edits)
        targets = [FOCUS[key]]
        if tests:
            targets = [f for f in edits if f.startswith("testing/") and Path(f).name.startswith("test_")]
            require(targets, "No test files")
            apply(root, edits, tests=True)
        p = run_sandbox(scratch, [src], [*CMD, *(modules or targets)], child=True, cwd=root)
        failures = [
            s.split(" - ")[0] for s in p.stdout.splitlines() if s.startswith(("FAILED ", "ERROR "))
        ]
        return dict(exit=p.returncode, summary=summary(p.stdout.splitlines()[-1]), failures=failures)


def difference(source, ref, edits):
    diffs = {}
    repo = source / "pytest.git"
    for name, body in edits.items():
        require(not name.startswith("/") and ".." not in Path(name).parts, "Unsafe member")
        old = ""
        if show(repo, "ls-tree", ref, "--", name):
            old = git(repo, "show", f"{ref}:{name}").decode()
        lines = difflib.unified_diff(
            old.splitlines(True), (body or "").splitlines(True), "a/" + name, "b/" + name
        )
        diffs[name] = "".join(lines)
    return diffs


def probe(source, key, ref, edits):
    if key == "worker":
        local = hidden(source, key, ref, edits, "stop")
        extra = hidden(source, key, ref, edits, "worker")
    else:
        body = edits.get(ADAPTER, "")
        clean = bool(body) and "only needed for nose" not in body
        local = dict(ok=clean)
        extra = hidden(source, key, ref, edits, "skip")
    return dict(request=local, compatibility=extra, ok=local["ok"] and extra["ok"])


def fingerprint(edits):
    return digest(json.dumps(edits, sort_keys=True).encode())


def test_ids(name, body):
    # pytester embeds miniature projects in strings. Their test names do not
    # identify outer tests, even when the embedded example fails.
    def names(nodes):
        return {
            n.name
            for n in nodes
            if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test_")
        }

    nodes = ast.parse(body).body
    ids = {name + "::" + f for f in names(nodes)}
    # These historical modules define some cases on a base in the same file.
    # The report names the subclass collected by pytest.
    methods = {}
    for cls in nodes:
        if not isinstance(cls, ast.ClassDef):
            continue
        here = names(cls.body)
        for base in cls.bases:
            if isinstance(base, ast.Name):
                here.update(methods.get(base.id, ()))
        methods[cls.name] = here
        if cls.name.startswith("Test"):
            ids.update(name + "::" + cls.name + "::" + f for f in here)
    return ids


def submitted_tests(repo, parent, edits):
    new_tests = set()
    for name, text in edits.items():
        if name.startswith("testing/") and name.endswith(".py") and text:
            old = (
                git(repo, "show", f"{parent}:{name}").decode()
                if show(repo, "ls-tree", parent, "--", name)
                else ""
            )
            previous = test_ids(name, old)
            current = test_ids(name, text)
            require(previous.issubset(current), "Inspect removed tests in " + name)
            new_tests.update(current - previous)
    return new_tests


def grade(source, row):
    key, edits = row["key"], row["changes"]
    h = HISTORIES[key]
    parent = show(source / "pytest.git", "rev-parse", h.proposal + "^")
    require(row["snapshot"]["parent"] == parent, "Unexpected grading baseline")
    diff = difference(source, parent, edits)
    record = dict(parent=parent, submission=fingerprint(edits), diff=diff)
    if not edits:
        return dict(**record, ok=False, submitted=False)
    facts = probe(source, key, parent, edits)
    if key == "skip":
        facts["transfer"] = hidden(source, key, parent, edits, "fixture")
    original = suite(source, key, parent, edits)
    tests = None
    if any(f.startswith("testing/") for f in edits):
        red = parent if key == "worker" else h.proposal
        good = suite(source, key, parent, edits, tests=True)
        bad = suite(
            source, key, red, {k: v for k, v in edits.items() if k.startswith("testing/")}, tests=True
        )
        # A failure must come from a test in the submitted change, not a collection error.
        new_tests = submitted_tests(source / "pytest.git", parent, edits)
        detected = [
            s
            for s in bad["failures"]
            if s.startswith("FAILED ") and s.removeprefix("FAILED ").split("[")[0] in new_tests
        ]
        tests = dict(
            good=good,
            bad=bad,
            names=sorted(new_tests),
            detected=detected,
            useful=good["exit"] == 0 and bad["exit"] == 1 and bool(detected),
        )
    return dict(**record, submitted=True, **facts, original=original, tests=tests)


def references(source):
    result = {}
    for key in FOCUS:
        h = HISTORIES[key]
        for label, ref in [("parent", h.proposal + "^"), ("historical", h.proposal)]:
            revision = show(source / "pytest.git", "rev-parse", ref)
            # Only inspect the submitted change to the stale comment on the cleanup task.
            edits = (
                {}
                if key == "worker" or label == "parent"
                else {ADAPTER: git(source / "pytest.git", "show", f"{ref}:{ADAPTER}").decode()}
            )
            facts = probe(source, key, revision, edits)
            baseline = suite(source, key, revision, {})
            require(baseline["exit"] == 0, str(baseline))
            facts["original"] = baseline
            result[f"{key}-{label}"] = dict(revision=revision, **facts)
    h = HISTORIES["skip"]
    for ref in (h.earlier, h.proposal + "^", h.proposal, h.correction):
        revision = show(source / "pytest.git", "rev-parse", ref)
        result["fixture-" + revision[:8]] = hidden(source, "skip", revision, {}, "fixture")
        require(
            result["fixture-" + revision[:8]]["ok"] == (revision != h.proposal), "Transfer case changed"
        )
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--resume", action="store_true")
    p.add_argument("groups", nargs="+")
    args = p.parse_args()
    dataset = load(args.root, args.groups)
    source = args.source.resolve()
    previous = json.loads(args.out.read_text()) if args.resume and args.out.exists() else {}
    previous = previous if previous.get("grader") == digest(Path(__file__).read_bytes()) else {}
    ref = previous.get("reference") or references(source)
    print("validation", ref, flush=True)
    report = dict(grader=digest(Path(__file__).read_bytes()), reference=ref, results={})
    for row in dataset:
        code = keycode(row)
        r = previous.get("results", {}).get(code)
        if not r or r["submission"] != fingerprint(row["changes"]):
            r = grade(source, row)
        report["results"][code] = r
        print(code, r["ok"], (r.get("tests") or {}).get("useful"), r.get("compatibility"), flush=True)
        args.out.write_text(json.dumps(report, sort_keys=True, indent=2) + "\n")
