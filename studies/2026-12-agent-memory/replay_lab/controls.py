"""Check exact published pytest selectors under a restricted local runtime. No dataset command is run."""

import argparse
import io
import json
import re
import subprocess
import sys
import tarfile
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git

from .catalog import LABELS, catalog, encode, parquet_rows
from .sources import RAW, datasets, repositories

PACKAGES = {
    "pallets/click": "click",
    "pallets/flask": "flask",
    "python-attrs/attrs": "attr",
    "ipython/traitlets": "traitlets",
    "psf/black": "black",
    "mpmath/mpmath": "mpmath",
    "sympy/sympy": "sympy",
}
RUN = r"""
import importlib,json,resource,sys,tempfile
from pathlib import Path
resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024**2,16*1024**2))
resource.setrlimit(resource.RLIMIT_CPU, (40,40))
import pytest
root=Path.cwd()
sys.path[:0]=[str(root/'src'),str(root)]
if sys.argv[1]=="hypothesis":
    sys.path[:0]=[str(root/'hypothesis-python/src'),str(root/'hypothesis-python')]
record={}
class Events:
    @pytest.hookimpl(trylast=True)
    def pytest_runtest_logreport(self,report):
        if report.when=='call' or report.outcome!='passed':
            status=report.outcome if report.when=='call' else 'unavailable'
            if hasattr(report,'wasxfail'):status='expected'
            record[report.nodeid]=status
module=importlib.import_module(sys.argv[1])
assert Path(module.__file__).resolve().is_relative_to(root)
with tempfile.NamedTemporaryFile(suffix=".ini",dir=root,delete=False) as ini:
    ini.write(b"[pytest]\n")
code=pytest.main(['-c',ini.name,'--rootdir=.','--confcutdir=.']+
                 ['-q','--tb=no','-p','no:cacheprovider','--disable-warnings',*sys.argv[2:]],plugins=[Events()])
print('\n__OUTCOME__'+json.dumps(dict(exit=int(code),outcomes=record)))
"""


def profile(venv, root):
    def tree(path):
        return "(subpath " + json.dumps(str(path.resolve())) + ")"

    python = (venv / "bin/python").resolve()
    if not (venv / "pyvenv.cfg").is_file() or not root.is_absolute() or root.resolve() == Path("/"):
        raise ValueError("Expected a dedicated environment and private temporary directory")
    return f"""(version 1)
(deny default)
(allow process-exec (literal {json.dumps(str(python))}))
(allow sysctl-read)
(allow file-read-metadata)
(allow file-map-executable (subpath "/System") (subpath "/usr/lib") {tree(python.parent.parent)} {tree(venv)})
(allow file-read* (literal "/") (subpath "/System") (subpath "/usr/lib") (subpath "/usr/share")
    (subpath "/private/var/db/timezone") (subpath "/private/var/db/dyld") (subpath "/private/etc")
    (literal "/dev/null") (literal "/dev/random") (literal "/dev/urandom")
    {tree(python.parent.parent)} {tree(venv)} {tree(root)})
(allow file-write* (literal "/dev/null") {tree(root)})
"""


def restricted(venv, root, code, *args, timeout=50):
    return subprocess.run(
        [
            "/usr/bin/sandbox-exec",
            "-p",
            profile(venv, root),
            venv / "bin/python",
            "-I",
            "-B",
            "-c",
            code,
            *args,
        ],
        cwd=root,
        env=dict(
            HOME=str(root),
            TMPDIR=str(root),
            PATH="/usr/bin:/bin",
            PYTEST_DISABLE_PLUGIN_AUTOLOAD="1",
            OPENBLAS_NUM_THREADS="1",
            PYTEST_ADDOPTS="",
            LANG="en_US.UTF-8",
            LC_ALL="en_US.UTF-8",
        ),
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=timeout,
    )


def preflight(venv, pytest_version="8.3.3"):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory).resolve()
        p = restricted(
            venv,
            root,
            r"""
import sys,pytest,socket,os
from pathlib import Path
assert sys.version_info[:3] in ((3,12,14),(3,9,25)) and pytest.__version__==sys.argv[2]
Path('allowed').write_text('ok')
for op in (lambda:Path(sys.argv[1]).read_bytes(), lambda:socket.socket().bind(('127.0.0.1',0))):
    try: op()
    except PermissionError: pass
    else: raise RuntimeError("missing restriction")
print(sys.version.split()[0])
""",
            str(Path(__file__).resolve()),
            pytest_version,
        )
        if p.returncode or p.stdout.strip() not in (b"3.12.14", b"3.9.25"):
            raise RuntimeError(("Local isolation unavailable", p.returncode, p.stderr[-650:]))
        return p.stdout.decode().strip()


def paths(data):
    files = set()
    for name in LABELS:
        for selector in data[name]:
            path, sep, _ = selector.partition("::")
            if not sep or not re.fullmatch(r"[\w][\w./-]*\.py", path) or ".." in path.split("/"):
                return []
            files.add(path)
    return sorted(files)


def observe(venv, archive, module, files, patches, *, recover=False):
    with tempfile.TemporaryDirectory(prefix="replay-grade-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(root, filter="data")
        for patch in patches:
            git(root, "apply", "--no-index", "--whitespace=nowarn", "-", data=patch.encode())
        if recover and module == "black" and (root / "src/black").is_dir():
            from forward_lab.runtime import configure

            configure(root, "black")
        if not all((root / p).is_file() for p in files):
            return dict(error="absent_test")
        p = restricted(venv, root, RUN, module, *files)
        if p.returncode or b"\n__OUTCOME__" not in p.stdout:
            return dict(error="import_or_runtime", detail=digest(p.stderr))
        result = json.loads(p.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
        if result["exit"] not in (0, 1):
            return dict(error="collection", exit=result["exit"])
        return result


def judge(data, pre, post):
    if pre.get("error") or post.get("error"):
        return dict(status="runtime", before=pre.get("error"), after=post.get("error"))
    before, after = pre["outcomes"], post["outcomes"]
    failing, passing = map(lambda k: set(data[k]), LABELS)
    if not failing or not passing or failing & passing:
        return dict(status="invalid_labels")
    missing = len((failing | passing) - (before.keys() & after.keys()))
    flips = sum(before.get(k) == "failed" and after.get(k) == "passed" for k in failing)
    stays = sum(before.get(k) == "passed" and after.get(k) == "passed" for k in passing)
    lost = sum(v == "passed" and after.get(k) != "passed" for k, v in before.items())
    if missing:
        status = "missing_selector"
    elif flips != len(failing):
        status = "no_exact_flip"
    elif stays != len(passing) or lost or post["exit"]:
        status = "regression_or_other_failure"
    else:
        status = "reproduced"
    return dict(
        status=status,
        required=len(failing),
        flipped=flips,
        failed_before=sum(before.get(k) == "failed" for k in failing),
        passed_after=sum(after.get(k) == "passed" for k in failing),
        regressions=len(passing),
        stayed=stays,
        lost=lost,
        missing=missing,
        observed=[len(before), len(after)],
    )


def resolve_selectors(data, pre, post):
    """Diagnostic only. A unique, identical target must exist in both collections."""
    if pre.get("error") or post.get("error"):
        return {}

    def one(label, names):
        if label in names:
            return label
        if "::" in label and "[" in label:
            hits = [x for x in names if x.partition(" ")[0] == label]
        elif re.fullmatch(r"test_\w+", label):
            hits = [x for x in names if x.rsplit("::", 1)[-1] == label]
        else:
            return None
        return hits[0] if len(hits) == 1 else None

    result = {}
    for label in set(data["FAIL_TO_PASS"] + data["PASS_TO_PASS"]):
        left = one(label, pre["outcomes"])
        if not left or left != one(label, post["outcomes"]) or left in result.values():
            return {}
        result[label] = left
    return {x: y for x, y in result.items() if x != y}


def grade(venv, repo, r, data, *, retry=None, module=None):
    files = paths(data)
    if not files and retry and all(re.fullmatch(r"test_\w+", k) for f in LABELS for k in data[f]):
        files = [
            x
            for x in retry["test_paths"]
            if re.fullmatch(r"[\w][\w./-]*\.py", x)
            and ".." not in x.split("/")
            and Path(x).name.startswith("test_")
        ]
    if not files:
        return dict(status="unsupported_selector")
    if r["base"] != data["base_commit"] or any(
        digest(data[k].encode()) != r[v] for k, v in (("patch", "code"), ("test_patch", "tests"))
    ):
        raise ValueError("Input mismatch")
    try:
        archive = git(repo, "archive", "--format=tar", r["base"])
        args = venv, archive, module or PACKAGES[r["repo"]], files
        pre = observe(*args, [data["test_patch"]], recover=bool(retry))
        post = observe(*args, [data["test_patch"], data["patch"]], recover=bool(retry))
        if (retry or module) and (mapping := resolve_selectors(data, pre, post)):
            corrected = {k: [mapping.get(label, label) for label in data[k]] for k in LABELS}
            secondary = dict(judge(corrected, pre, post), mapping=mapping)
            if module:
                return dict(judge(data, pre, post), diagnostic=secondary)
            return secondary
        return judge(data, pre, post)
    except subprocess.TimeoutExpired:
        return dict(status="timeout")
    except (tarfile.FilterError, ValueError):
        return dict(status="materialization")


def in_panel(name, entry):
    if entry["status"] != "verified" or name not in PACKAGES:
        return False
    if name != "sympy/sympy":
        return True
    # Use the 2021 onward window from the existing historical panel. Leave number theory out.
    return entry["landed"] >= 1609459200 and not any(
        p.startswith(("sympy/crypto/", "sympy/ntheory/")) for p in entry["paths"] + entry["test_paths"]
    )


def run(raw, venv, only, workers, retry=False):
    if sys.platform != "darwin":
        raise ValueError("This optional host check requires the macOS sandbox")
    version = preflight(venv)
    supported = {k for k in PACKAGES if (version == "3.9.25") == (k == "sympy/sympy")}
    if only and not set(only) <= supported:
        raise ValueError("Use 3.9.25 for SymPy and 3.12.14 for the other controls")
    datasets(raw)
    records = catalog(raw)
    repos = {k: path for k, path, _ in repositories(raw) if k in supported and (not only or k in only)}
    wanted = {}
    retry_rows = {}
    for name in repos:
        if retry and name != "sympy/sympy":
            first = {
                r["id"]: r["status"]
                for r in map(
                    json.loads,
                    (raw / "controls" / (name.replace("/", "__") + ".jsonl")).read_text().splitlines(),
                )
            }
        for entry in map(
            json.loads, (raw / "landings" / (name.replace("/", "__") + ".jsonl")).read_text().splitlines()
        ):
            if in_panel(name, entry):
                if retry and name != "sympy/sympy":
                    status = first[entry["id"]]
                    if status not in ("missing_selector", "unsupported_selector") and not (
                        name in ("pallets/flask", "psf/black") and status == "runtime"
                    ):
                        continue
                if retry:
                    retry_rows[entry["id"]] = entry
                wanted[entry["id"]] = records[entry["id"]]
    payload = {
        row["instance_id"].lower(): row
        for s, f, i, row in parquet_rows(raw, select=set(wanted), labels=True)
        if wanted[row["instance_id"].lower()]["origin"] == [s, f, i]
    }
    if retry and version == "3.9.25":
        # The original SymPy runner used bare function names. Identify these without consulting outcomes.
        wanted = {key: rec for key, rec in wanted.items() if not paths(payload[key])}
    out = raw / ("recovery" if retry else "controls")
    out.mkdir(exist_ok=True)

    def check(key):
        rec = wanted[key]
        return dict(
            id=key,
            python=version,
            **grade(venv, repos[rec["repo"]], rec, payload[key], retry=retry_rows.get(key)),
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for name in sorted(repos):
            stream = [k for k, r in wanted.items() if r["repo"] == name]
            counts = Counter()
            with (out / (name.replace("/", "__") + ".jsonl")).open("w") as log:
                for r in pool.map(check, stream):
                    counts[r["status"]] += 1
                    print(encode(r), file=log, flush=True)
                    if counts.total() % 50 == 0:
                        print(name, counts.total(), dict(counts), flush=True)
            print(name, dict(counts), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--venv", type=Path, required=True)
    parser.add_argument("--only", nargs="+", choices=PACKAGES)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument(
        "--retry", action="store_true", help="Run separately scored selector and runtime diagnostics"
    )
    args = parser.parse_args()
    run(args.raw.resolve(), args.venv.resolve(), args.only, args.workers, args.retry)
