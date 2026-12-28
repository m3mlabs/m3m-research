"""Trace the existing and new behavior checks on each scheduled checkout, outside participant workspaces."""

import argparse
import io
import json
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git

from .catalog import catalog, encode, parquet_rows
from .controls import paths, preflight, restricted
from .dataset import index
from .episodes import build
from .fresh import MODULES, runtime_id
from .links import source_path
from .sources import HERE, RAW, datasets, repositories
from .timeline import load

# No package installation, project command or network in the child. Limit the
# trace to lines in the production files touched by the historical patch.
TRACE = r"""
import importlib,json,resource,sys,tempfile
from pathlib import Path
resource.setrlimit(resource.RLIMIT_FSIZE,(16*1024**2,16*1024**2))
resource.setrlimit(resource.RLIMIT_CPU,(40,40))
import pytest
root=Path.cwd()
sys.path[:0]=[str(root/'src'),str(root)]
module=sys.argv[1]
if module=="hypothesis":
    sys.path[:0]=[str(root/'hypothesis-python/src'),str(root/'hypothesis-python')]
assert Path(importlib.import_module(module).__file__).resolve().is_relative_to(root)
spec=json.loads(sys.argv[2])
targets=set(spec["tests"])
files=sorted({t.split("::")[0] for t in targets if (root/t.split("::")[0]).is_file()})
watched={str(root/name): name for name in spec["paths"]}
seen=set()
outcomes={}
failed={}
executed={}
def trace(frame,event,arg):
    filename=frame.f_code.co_filename
    if filename not in watched:
        return
    if event=="line":
        seen.add((watched[filename],frame.f_lineno))
    return trace
class Events:
    @pytest.hookimpl(tryfirst=True)
    def pytest_runtest_makereport(self,item,call):
        if call.when=="call" and call.excinfo is not None:
            failed[item.nodeid]=call.excinfo.type.__name__
    def pytest_collection_modifyitems(self,items):
        items[:]=[item for item in items if item.nodeid in targets]
    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_call(self,item):
        old=sys.gettrace()
        seen.clear()
        if spec["trace"]:
            sys.settrace(trace)
        try:
            yield
        finally:
            if spec["trace"]:
                sys.settrace(old)
            executed[item.nodeid]=sorted(seen)
    @pytest.hookimpl(trylast=True)
    def pytest_runtest_logreport(self,report):
        if report.when=='call' or report.outcome!='passed':
            status=report.outcome if report.when=='call' else 'unavailable'
            if hasattr(report,'wasxfail'):
                status='expected'
            outcomes[report.nodeid]=status
code=5
if files:
    with tempfile.NamedTemporaryFile(suffix=".ini",dir=root,delete=False) as ini:
        ini.write(b"[pytest]\n")
    args=['-c',ini.name,'--rootdir=.','--confcutdir=.','-q','--tb=no','-p','no:cacheprovider',
          '--disable-warnings','--continue-on-collection-errors',*files]
    code=pytest.main(args,plugins=[Events()])
print('\n__TRACE__'+json.dumps(dict(exit=int(code),status=outcomes,lines=executed,failed=failed)))
"""


def inputs(raw):
    jobs = index(build(HERE.parent / "results", True))
    records = catalog(raw)
    tasks = {}
    for s, f, i, r in parquet_rows(raw, select=set(jobs), labels=True):
        k = r["instance_id"].lower()
        rec = records[k]
        if rec["origin"] != [s, f, i]:
            continue
        if (
            not paths(r)
            or rec["base"] != r["base_commit"]
            or not r["FAIL_TO_PASS"]
            or digest(r["patch"].encode()) != rec["code"]
            or digest(r["test_patch"].encode()) != rec["tests"]
        ):
            raise ValueError("Patch or selector mismatch")
        tasks[k] = r
    if tasks.keys() != jobs.keys():
        raise ValueError("Missing assignments")
    return jobs, tasks, index(load(raw))


def execute(venv, archive, module, watched, tests, patches, edit=None, trace=True):
    if not tests:
        return dict(exit=5, status={}, lines={})
    with tempfile.TemporaryDirectory(prefix="exercise-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
            tar.extractall(root, filter="data")
        for patch in patches:
            git(root, "apply", "--no-index", "--whitespace=nowarn", "-", data=patch.encode())
        if edit is not None:
            edit(root)
        spec = encode(dict(paths=watched, tests=sorted(tests), trace=trace))
        try:
            p = restricted(venv, root, TRACE, module, spec)
        except subprocess.TimeoutExpired:
            return dict(error="timeout", status={}, lines={})
        if p.returncode or b"\n__TRACE__" not in p.stdout:
            return dict(error="runtime", status={}, lines={})
        result = json.loads(p.stdout.rsplit(b"\n__TRACE__", 1)[1])
        if not (result["status"].keys() <= set(tests) and result["lines"].keys() <= set(tests)):
            raise ValueError("Unexpected test node")
        return result


def check_envs(envs):
    if preflight(envs / "fresh39", "7.4.4") != "3.9.25" or preflight(envs / "fresh312") != "3.12.14":
        raise ValueError("Runtime mismatch")


def predecessors(job):
    return job["allowed_earlier_jobs"].split("|") if job["allowed_earlier_jobs"] else []


def run(raw, envs, output, workers, only):
    check_envs(envs)
    datasets(raw)
    repos = {n: path for n, path, _ in repositories(raw)}
    jobs, tasks, history = inputs(raw)
    keys = [k for k in jobs if predecessors(jobs[k]) and (not only or k in only)]
    if only and set(keys) != set(only):
        raise ValueError("Unknown or first job")
    output.mkdir(exist_ok=False, parents=True)

    def check(k):
        job = jobs[k]
        t = history[k]
        venv = envs / ("fresh" + runtime_id(t))
        data = tasks[k]
        source = git(repos[t["repo"]], "archive", "--format=tar", job["checkout"])
        earlier = {test for w in predecessors(job) for test in tasks[w]["FAIL_TO_PASS"]}
        current = set(data["FAIL_TO_PASS"])
        watched = [p for p in t["paths"] if source_path(p)]
        results = dict(id=k, base=job["checkout"])
        for name, tests, add in (("earlier", earlier, []), ("current", current, [data["test_patch"]])):
            for stage, fix in (("before", []), ("after", [data["patch"]])):
                results[name + "_" + stage] = execute(
                    venv, source, MODULES[t["repo"]], watched, tests, add + fix
                )
        (output / (k + ".json")).write_text(encode(results) + "\n")
        return (
            k,
            len(earlier),
            len(results["earlier_after"]["status"]),
            len(current),
            len(results["current_after"]["status"]),
        )

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, entry in enumerate(pool.map(check, keys)):
            print(i + 1, *entry, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--envs", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--only", nargs="*")
    a = p.parse_args()
    run(a.raw.resolve(), a.envs.resolve(), a.out, a.workers, a.only)
