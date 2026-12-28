"""Locate one fixed test obligation per public assignment without participant artifacts."""

import argparse
import io
import json
import subprocess
import tarfile
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from replay_lab.controls import restricted

from .adjudicate import CHECK
from .collect import write
from .effects import DEST, lines_of
from .packets import tag
from .real import population, runtime
from .score import get, lines, stable
from .selector_evidence import encode
from .survival import check_env, files_at

INSTRUMENT = r"""
focus=sys.argv.pop(2)
loc={}
class Events:
    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(self,item,call):
        outcome=yield
        if str(item.nodeid)!=focus or call.when!="call":
            return
        loc['defined']=item.location[1]+1 if isinstance(item.location[1],int) else 0
        if not call.excinfo:
            return
        exc=call.excinfo
        loc["kind"]=exc.typename
        frames=exc.traceback
        path=(root/focus.split("::")[0]).resolve()
        loc["source"]=[f.lineno+1 for f in frames if Path(str(f.path)).resolve()==path]
        loc["last"]=[Path(str(frames[-1].path)).name,frames[-1].lineno+1] if frames else []
"""
PROGRAM = CHECK.replace("class Events:", INSTRUMENT).replace(
    "outcomes=record", "outcomes=record,trace=loc"
)


def frame(items):
    known = {r["id"]: (r["roles"], r["names"]) for r in lines_of("test-evidence")}
    assert len(items) == len(known) == 167
    jobs = []
    for number, k in enumerate(sorted(items, key=lambda key: tag("specify|" + key)), 1):
        item = items[k]
        mod, names = known[k]
        refs = {tag(k + "\0" + s): s for s in item["spec"]["FAIL_TO_PASS"]}
        assert sorted(refs) == [n for n, char in zip(names, mod) if char == "T"]
        digest = min(refs)
        selector = refs[digest]
        jobs.append(
            dict(
                number=number,
                id=k,
                base=item["meta"]["base"],
                target=digest,
                index=names.index(digest),
                selector=selector,
            )
        )
    return jobs


def trace(root, venv, module, focus, paths):
    assert "trace=loc" in PROGRAM and "140,140" in PROGRAM
    try:
        p = restricted(venv.resolve(), root, PROGRAM, module, focus, *paths, timeout=200)
    except subprocess.TimeoutExpired:
        return dict(error="timeout")
    if b"sandbox-exec:" in p.stderr:
        raise RuntimeError("Sandbox unavailable")
    if p.returncode or b"\n__OUTCOME__" not in p.stdout:
        return dict(error="exit", code=p.returncode)
    result = json.loads(p.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
    if result["exit"] not in (0, 1):
        return dict(error="collection", exit=result["exit"])
    return result


def measure(parent, record, item):
    folder = parent / "specification"
    output = folder / (str(record["number"]) + ".json")
    if output.exists():
        assert all(get(output)[k] == v for k, v in record.items())
        return get(output)
    focus = record["selector"]
    venv, tree, module, paths = runtime(item, parent)
    with tempfile.TemporaryDirectory(prefix="obligation-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(tree)) as stream:
            stream.extractall(root, filter="data")
        git(
            root,
            "apply",
            "--no-index",
            "--whitespace=nowarn",
            "-",
            data=item["spec"]["test_patch"].encode(),
        )
        (test,) = files_at(root, [focus])
        assert test in paths
        body = (root / test).read_text()
        stable(folder / (str(record["number"]) + ".source"), body)
        observed = trace(root, venv, module, focus, paths)
        details = observed.pop("trace", {})
        for n in details.get("source", []):
            assert 0 < n <= len(body.splitlines())
        final = dict(
            **record, fixture=tag(body), size=len(body.splitlines()), sites=details, result=observed
        )
        write(output, final)
        return final


def release(observations):
    identities = {r["id"]: r["names"] for r in lines_of("test-evidence")}
    for s in observations:
        key = s["id"]
        basis = {tag(key + "\0" + t): t for t in s["result"].get("outcomes", {})}
        names = identities[key]
        extra = sorted(basis.keys() - set(names))
        order = [basis.get(q, q) for q in names + extra]
        r = encode(order, s["result"])
        yield dict(**{k: v for k, v in s.items() if k != "result"}, extra=extra, trace=r)


def main(parent, mode, workers):
    items = population()
    jobs = frame(items)
    lines(DEST / "specification.jsonl", jobs)
    print("Fixed", len(jobs), "tests")
    if mode == "plan":
        return
    if mode == "run":
        check_env(parent)
        (parent / "specification").mkdir(exist_ok=True)
        with ThreadPoolExecutor(workers) as pool:
            for i, r in enumerate(pool.map(lambda d: measure(parent, d, items[d["id"]]), jobs), 1):
                if i % 5 == 0 or i == len(jobs):
                    print(i, "of", len(jobs), flush=True)
    observed = []
    for r in jobs:
        folder = parent / "specification"
        o = get(folder / (str(r["number"]) + ".json"))
        assert all(o[k] == v for k, v in r.items())
        assert tag((folder / (str(r["number"]) + ".source")).read_text()) == o["fixture"]
        observed.append(o)
    lines(DEST / "specification-traces.jsonl", release(observed))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["plan", "run", "check"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    opts = p.parse_args()
    if not __debug__:
        raise RuntimeError("Enable assertions")
    main(opts.root.resolve(), opts.mode, opts.workers)
