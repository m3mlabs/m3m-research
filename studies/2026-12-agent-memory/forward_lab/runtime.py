"""Python paths for the clients and independently sandboxed evaluations."""

import io
import os
import shlex
import tarfile
import tempfile
from contextlib import contextmanager
from pathlib import Path

from field_lab.grade import CMD, safe, summary
from field_lab.history import git
from field_lab.witness import run_sandbox
from native_lab.bundle import require

BLACK_VERSION = "version = '24.0.0+replay'\n"


def configure(root, project):
    if project == "black":
        version = root / "src" / "_black_version.py"
        require(not version.exists() and not version.is_symlink(), "Already versioned")
        version.write_text(BLACK_VERSION)


def launch(w, python):
    configure(w.repo, w.info["project"])
    exports = {
        "PYTHONPATH": str(w.repo / "src"),
        "PYTHONNOUSERSITE": "1",
        "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        "PYTHONDONTWRITEBYTECODE": "1",
        "BLACK_CACHE_DIR": str(w.root / "editor" / "tmp" / "black-cache"),
    }
    for name in ["python", "python3", "pytest"]:
        script = w.bin / name
        cmd = shlex.quote(os.path.abspath(python)) + (" -m pytest" if name == "pytest" else "")
        export = "".join(f"export {k}={shlex.quote(v)}\n" for k, v in exports.items())
        script.write_text("#!/bin/sh\n" + export + "exec " + cmd + ' "$@"\n')
        script.chmod(0o700)
    require(not w.git("status", "--porcelain"), "Setup changed the task")


@contextmanager
def checkout(source, project, rev):
    with tempfile.TemporaryDirectory(prefix="handoff-test-") as tmp:
        scratch = Path(tmp).resolve()
        root = scratch / "project"
        root.mkdir()
        data = git(source / (project + ".git"), "archive", "--format=tar", rev)
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            archive.extractall(root, filter="data")
        configure(root, project)
        yield root


def overlay(root, edits, *, tests=False):
    for name, content in edits.items():
        p = safe(name, root)
        if name.startswith("src/") and p.suffix == ".py":
            pass
        elif tests and name.startswith("tests/"):
            pass
        else:
            continue
        if content is None:
            p.unlink()
        else:
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_text(content)


def suite(source, project, rev, edits, targets, *, tests=False, verbose=False):
    require(targets, "No tests specified")
    with checkout(source, project, rev) as root:
        overlay(root, edits, tests=tests)
        result = run_sandbox(root.parent, [root / "src"], [*CMD, *targets], cwd=root)
        if verbose:
            print(result.stdout[-1300:], result.stderr[-450:])
        failures = [
            s.split(" - ")[0] for s in result.stdout.splitlines() if s.startswith(("FAILED ", "ERROR "))
        ]
        return dict(
            exit=result.returncode, summary=summary(result.stdout.splitlines()[-1]), failures=failures
        )
