"""Replay a natural sequence of JuliaSyntax regressions against the actual parents and landings."""

import argparse
import csv
import io
import json
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git

from .dataset import sheet
from .sources import HERE, RAW, repositories
from .timeline import load

PROJECT = "julialang/juliasyntax.jl"
CHANGES = (393, 397, 452, 478, 480, 495, 497, 518, 523, 538, 566, 583)
EXPECTED = dict(
    call="other",
    bracket="other",
    paren="other",
    function_comment="block",
    array_comment="other",
    let_comment="other",
    complete="none",
    mismatched="none",
    let="other",
)
MODES = ("statement", "all")


def restricted(runtime, root, script):
    binary = runtime / "bin/julia"
    if not binary.is_file() or not binary.resolve().is_relative_to(runtime) or runtime == Path("/"):
        raise ValueError("Need unpacked Julia runtime")

    def tree(p):
        return "(subpath " + json.dumps(str(p)) + ")"

    policy = f"""(version 1)
(deny default)
(allow process-exec (literal {json.dumps(str(binary))}))
(allow sysctl-read)
(allow file-read-metadata)
(allow file-map-executable (subpath "/System") (subpath "/usr/lib") {tree(runtime)})
(allow file-read* (literal "/") (subpath "/System") (subpath "/usr/lib") (subpath "/usr/share")
    (subpath "/private/var/db/timezone") (subpath "/private/var/db/dyld") (literal "/private/etc")
    (literal "/dev/null") (literal "/dev/random") (literal "/dev/urandom")
    {tree(runtime)} {tree(root)})
(allow file-write* (literal "/dev/null") {tree(root)})
"""
    p = subprocess.run(
        [
            "/usr/bin/sandbox-exec",
            "-p",
            policy,
            binary,
            "--startup-file=no",
            "--history-file=no",
            "--compiled-modules=no",
            "--compile=min",
            "--threads=1",
            "-e",
            script,
        ],
        cwd=root,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        text=True,
        timeout=80,
        env=dict(
            HOME=str(root),
            TMPDIR=str(root),
            PATH="/usr/bin:/bin",
            JULIA_DEPOT_PATH=str(root / ".julia"),
            JULIA_LOAD_PATH="@stdlib",
            JULIA_PKG_OFFLINE="true",
            OPENBLAS_NUM_THREADS="1",
        ),
    )
    if p.returncode:
        raise RuntimeError((p.returncode, p.stderr[:850]))
    return p.stdout


def preflight(runtime):
    with tempfile.TemporaryDirectory() as d:
        test = r"""
@assert VERSION == v"1.11.7"
write("local", "test")
try
    read(OUTSIDE, String)
    error("unrestricted read")
catch err
    err isa SystemError || rethrow()
end
using Sockets
try
    listen(ip"127.0.0.1",0)
    error("unrestricted network")
catch err
    err isa Base.IOError || rethrow()
end
println("ok")
"""
        result = restricted(
            runtime, Path(d).resolve(), test.replace("OUTSIDE", json.dumps(str(Path(__file__).resolve())))
        )
        if result.strip() != "ok":
            raise ValueError("Missing Julia isolation")


def parse(output):
    labels = {"message", "request"} | {k + "_" + mode for k in EXPECTED for mode in MODES}
    checks = {}
    for line in output.splitlines():
        if line.startswith("CHECK\t"):
            _, k, v = line.split("\t")
            if k in checks or k not in labels or not v:
                raise ValueError("Unexpected check")
            checks[k] = v
    if checks.keys() != labels or any(
        v not in ({"true", "false"} if k in {"request", "message"} else {"none", "other", "block"})
        for k, v in checks.items()
    ):
        raise ValueError("Incomplete probe")
    return checks


def validate(runs):
    order = [(n, stage) for n in CHANGES for stage in ("parent", "landed")]
    if [(r["pr"], r["stage"]) for r in runs] != order * 2:
        raise ValueError("Incomplete replay")
    first = runs[: len(order)]
    if first != runs[len(order) :]:
        raise ValueError("Unstable behavior")
    for r in first:
        if (r["stage"] == "landed") != (r["request"] == "true"):
            raise ValueError(("No request flip", r["pr"], r["stage"]))
    if any(first[-1][name + "_" + m] != v for name, v in EXPECTED.items() for m in MODES):
        raise ValueError("Unverified final behavior")
    return first


def run(raw, runtime, out, workers):
    preflight(runtime)
    repo = next(path for n, path, _ in repositories(raw) if n == PROJECT)
    with (HERE.parent / "results/replay.csv").open() as f:
        scheduled = {
            r["id"]: r for r in csv.DictReader(f) if r["reviewable"] == "1" and r["in_queue"] == "1"
        }
    data = {t["id"]: t for t in load(raw) if t["repo"] == PROJECT}
    script = (HERE / "parse.jl").read_text()
    entries = []
    last = None
    for n in CHANGES:
        k = PROJECT.replace("/", "__") + "-" + str(n)
        t = data[k]
        before = scheduled[k]["opening_base"]
        rev = t["landing"]
        if git(repo, "rev-parse", rev + "^1").decode().strip() != before:
            raise ValueError("Not a direct parent")
        if last:
            git(repo, "merge-base", "--is-ancestor", last, before)
        last = rev
        for stage, commit in (("parent", before), ("landed", rev)):
            entries.append((n, stage, commit))

    def check(row):
        n, stage, commit = row
        bundle = git(repo, "archive", "--format=tar", commit, "src")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            with tarfile.open(fileobj=io.BytesIO(bundle)) as tar:
                tar.extractall(root, filter="data")
            rec = parse(restricted(runtime, root, f"change_number={n}\n" + script))
        print(
            n, stage, rec["request"], rec["message"], *(rec[key + "_all"] for key in EXPECTED), flush=True
        )
        return dict(pr=n, stage=stage, revision=commit, **rec)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        runs = list(pool.map(check, entries * 2))
    result = validate(runs)
    with out.open("x") as f:
        f.write(sheet(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--runtime", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    run(a.raw.resolve(), a.runtime.resolve(), a.out, a.workers)
