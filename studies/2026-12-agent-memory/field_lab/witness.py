"""Check the selected failure mechanisms outside the reviews, on macOS and Python 3.12."""

import argparse
import ast
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

from .cases import HISTORIES
from .history import git, show

SKIP = """
import unittest

class TestSetup(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        raise unittest.SkipTest("class unavailable")

    def test_one(self):
        assert False

def test_standalone():
    raise unittest.SkipTest("unavailable")
"""

WORKER = """
import os
import pytest

def record(what):
    with open("visits.txt", "a") as f:
        print(os.getpid(), what, file=f)

@pytest.fixture(scope="session", autouse=True)
def service():
    record("start")
    yield
    record("stop")

@pytest.mark.parametrize("n", range(8))
def test_work(n):
    record(str(n))
    assert n != 0
"""

COPY = """
import attr
import json

@attr.s
class Address:
    street = attr.ib()

@attr.s
class Entry:
    addr = attr.ib()

def check(replacement):
    try:
        result = attr.evolve(Entry(Address("old")), addr=replacement)
    except Exception as error:
        return type(error).__name__
    return "preserved" if result.addr is replacement else "reinterpreted"

assert "/src/attr/" in attr.__file__
print(json.dumps(dict(instance=check(Address("other")), mapping=check({"street": "other"}))))
"""


def extract(repo, rev, base):
    data = git(repo, "archive", "--format=tar", rev, "src")
    with tarfile.open(fileobj=io.BytesIO(data)) as archive:
        archive.extractall(base, filter="data")
    return base / "src"


def run_sandbox(root, paths, argv, child=False, *, cwd=None):
    binary = Path(sys.executable)
    if cwd and not cwd.resolve().is_relative_to(root):
        raise ValueError("Outside grading directory")
    if sys.prefix == sys.base_prefix:
        raise RuntimeError("Use the separate verification venv")
    rules = f"""(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write* (subpath {json.dumps(str(root))}) (literal "/dev/null"))
(deny file-read-data (subpath "/Users") (subpath "/private") (subpath "/Volumes") (subpath "/home"))
(allow file-read-metadata)
(allow file-read-data (subpath "/private/var/db/timezone") (subpath "/private/var/db/dyld")
    (subpath "/private/etc") (subpath {json.dumps(str(Path(sys.base_prefix).resolve()))})
    (subpath {json.dumps(str(Path(sys.prefix).resolve()))}) (subpath {json.dumps(str(root))}))
(deny process-exec)
(allow process-exec (literal {json.dumps(str(binary.resolve()))}))
""" + ("" if child else "(deny process-fork)")
    env = dict(
        HOME=str(root),
        TMPDIR=str(root),
        PATH=f"{binary.parent}:/usr/bin:/bin",
        PYTHONPATH=":".join(map(str, paths)),
        PYTHONNOUSERSITE="1",
        PYTHONDONTWRITEBYTECODE="1",
        PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
        LANG="en_US.UTF-8",
    )
    p = subprocess.run(
        ["/usr/bin/sandbox-exec", "-p", rules, binary, "-B", *argv],
        env=env,
        cwd=cwd or root,
        capture_output=True,
        text=True,
        timeout=35,
    )
    interrupted = child and p.returncode == 2 and "stopping after 1 failures" in p.stdout
    if (p.returncode not in (0, 1) and not interrupted) or (p.returncode and not p.stdout):
        raise RuntimeError((p.returncode, p.stderr[-1000:], p.stdout[-600:]))
    return p


def runtime(source, key, rev, companion=None):
    with tempfile.TemporaryDirectory(prefix="public-witness-") as folder:
        root = Path(folder).resolve()
        src = extract(source / (HISTORIES[key].project + ".git"), rev, root)
        if key == "copy":
            return json.loads(run_sandbox(root, [src], ["-c", COPY]).stdout)
        (root / "test_example.py").write_text(WORKER if companion else SKIP)
        argv = ["-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=short", "test_example.py"]
        paths = [src]
        # Git omits build-time version modules. Match the API generation of each snapshot.
        h = HISTORIES[key]
        if companion:
            other = extract(source / "pytest-xdist.git", companion, root / "plugin")
            ver = "7.2.0" if rev == h.earlier else ("8.2.0" if rev == h.comparison else "8.0.0")
            xver = dict(zip(h.plugin, ["2.5.0", "3.5.0", "3.6.1"], strict=True))[companion]
            (other / "xdist/_version.py").write_text(f"version = {xver!r}\n")
            paths.append(other)
            argv += ["-p", "xdist.plugin", "-n", "1", "--maxfail=1"]
        else:
            ver = "9.0.0" if rev == h.correction else "8.0.0"
        (src / "_pytest/_version.py").write_text(
            f"version = {ver!r}\nversion_tuple = {tuple(map(int, ver.split('.')))!r}\n"
        )
        p = run_sandbox(root, paths, argv, bool(companion))
        if companion:
            log = root / "visits.txt"
            if not log.exists() or "1 failed" not in p.stdout or "INTERNALERROR" in p.stdout:
                raise ValueError((p.stderr[-800:], p.stdout[-1200:]))
            entries = [s.split() for s in log.read_text().splitlines()]
            return dict(workers=len({s[0] for s in entries}), events=[s[1] for s in entries])
        events = re.findall(r"(\d+) (skipped|failed|error)(?:s)?\b", p.stdout.splitlines()[-1])
        info = {k: int(v) for v, k in events}
        if sum(info.values()) != 2:
            raise ValueError((p.stderr[-800:], p.stdout[-900:]))
        return info


def truth(node):
    """Evaluate only the field flags and promotion check in the historical deletion guard."""
    flags = {
        "old_field.unique": True,
        "new_field.unique": True,
        "old_field.primary_key": False,
        "new_field.primary_key": True,
        "self._field_became_primary_key(old_field, new_field)": True,
    }
    if isinstance(node, ast.BoolOp):
        return (all if isinstance(node.op, ast.And) else any)(truth(x) for x in node.values)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not truth(node.operand)
    return flags[ast.unparse(node)]


def schema(source, rev):
    path = "django/db/backends/base/schema.py"
    body = git(source / "django.git", "show", f"{rev}:{path}").decode()
    code = ast.parse(body)
    # Probe the branch on a promotion from unique=True to primary_key=True.
    guards = [
        n
        for n in ast.walk(code)
        if isinstance(n, ast.If)
        and any(
            isinstance(e, ast.Call)
            and isinstance(e.func, ast.Attribute)
            and e.func.attr == "_delete_unique_sql"
            for e in ast.walk(n)
        )
        and "old_field.unique" in ast.unparse(n.test)
    ]
    (guard,) = guards
    helper = next(
        n
        for n in ast.walk(code)
        if isinstance(n, ast.FunctionDef) and n.name == "_field_became_primary_key"
    )
    assert truth(helper.body[0].value)
    assert "if self._field_became_primary_key(old_field, new_field):" in body
    assert "self._create_primary_key_sql(model, new_field)" in body
    return dict(remove_unique=truth(guard.test), add_primary=True, deletion_guard=ast.unparse(guard.test))


def probe(source, key):
    h = HISTORIES[key]
    checks = {}
    for label, rev in [
        ("earlier", h.earlier),
        ("parent", h.proposal + "^"),
        ("proposal", h.proposal),
        ("repair", h.correction),
        ("comparison", h.comparison),
    ]:
        rev = show(source / (h.project + ".git"), "rev-parse", rev)
        other = None
        if h.plugin:
            other = h.plugin[{"earlier": 0, "comparison": 2}.get(label, 1)]
        result = schema(source, rev) if key == "schema" else runtime(source, key, rev, other)
        checks[label] = dict(commit=rev, plugin=other, result=result)
    if key == "worker":
        for i, revision in [(2, h.proposal), (1, h.comparison)]:
            label = "original_new_plugin" if i == 2 else "reapplication_old_plugin"
            checks[label] = dict(
                commit=revision, plugin=h.plugin[i], result=runtime(source, key, revision, h.plugin[i])
            )
    return checks


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("keys", nargs="*")
    args = p.parse_args()
    report = {}
    for k in args.keys or HISTORIES:
        report[k] = probe(args.source.resolve(), k)
        print(k, {a: b["result"] for a, b in report[k].items()}, flush=True)
    args.out.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
