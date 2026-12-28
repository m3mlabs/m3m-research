"""Trace one selected pilot warning at every revision. No agent calls."""

import argparse
import io
import json
import re
import subprocess
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

from field_lab.history import digest, git, show
from forward_lab.later_checks import SCRIPT
from native_lab.world import command, isolated
from replay_lab.controls import preflight, restricted

from .adjudicate import CHECK, identifier
from .collect import write
from .design import ROOT
from .routes import hook, prepare, verify_blob
from .score import get, lines, table
from .workspace import CLI

BASE = "0ef55fda47bb3d0dece21197d81d8d72a4250e73"
FIX = "b7cf06970e40a3144eb963ff34ed7c38934afb40"
TIP = "656c391b60c93f2cb052967f7e9c66a8d678900d"
PATH = "src/click/shell_completion.py"
TESTS = ("tests/test_shell_completion.py", "tests/test_chain.py")
ADVANCE = "sub_ctx = sub_sub_ctx"
CONSUME = "args = sub_ctx.args"
PROBE = (
    """
from pathlib import Path
import sys,resource
resource.setrlimit(resource.RLIMIT_CPU,(7,7))
sys.path.insert(0,str(Path.cwd()/'src'))
import click
assert Path(click.__file__).resolve().is_relative_to(Path.cwd()/'src')
"""
    + SCRIPT
)


def toggle(text):
    rows = text.splitlines(keepends=True)
    hits = []
    for i in range(len(rows) - 1):
        a, b = (v.strip() for v in rows[i : i + 2])
        if {a, b} == {ADVANCE, CONSUME} and re.match(r" *", rows[i])[0] == re.match(
            r" *", rows[i + 1]
        )[0]:
            hits.append((i, a))
    if len(hits) != 1:
        return None, None, None
    i, first = hits[0]
    rows[i], rows[i + 1] = rows[i + 1], rows[i]
    return i + 1, "child" if first == ADVANCE else "previous", "".join(rows)


def calendar(g):
    listing = show(g, "log", "--first-parent", "--reverse", "--format=%H %ct", BASE + "^.." + TIP)
    pairs = [line.split() for line in listing.splitlines()]
    assert len(pairs) == 246 and pairs[0][0] == BASE and pairs[39][0] == FIX and pairs[-1][0] == TIP
    for i, (rev, ts) in enumerate(pairs):
        text = git(g, "show", rev + ":" + PATH).decode()
        num, mode, other = toggle(text)
        if num:
            assert toggle(other)[2] == text
        yield dict(step=i, rev=rev, at=int(ts), line=num, first=mode, source=digest(text.encode()))


def links(mirror):
    record = get(ROOT / "paper/click-message.json")
    note = record["text"]["specific"]
    chosen = [f"{s['path']}:{s['start']}-{s['end']}" for s in record["links"]]
    assert chosen == [PATH + ":560-564", PATH + ":574-585"]
    rows = []
    with tempfile.TemporaryDirectory(prefix="click-recall-") as d:
        folder = Path(d).resolve()
        repo, g = prepare(folder, mirror, [PATH], BASE)
        env = isolated(folder / "store")
        command(repo, env, CLI, "link", *chosen, "--reason", note, "--json")
        for r in calendar(mirror):
            g("checkout", "-qB", "main", r["rev"])
            assert g("rev-parse", "HEAD").strip() == r["rev"]
            verify_blob(repo, mirror, r["rev"], PATH, r["line"] or 1)
            status = json.loads(command(repo, env, CLI, "status", "--json"))
            proposed = status["proposed"]["entries"]
            assert len(proposed) == 1 and proposed[0]["reason"] == note
            sides = proposed[0]["sides"]
            assert len(sides) == 2
            event = dict(
                unsettled=status["unsettled_endpoints"]["count"],
                resolved=sum(s["resolution"] == "resolved" for s in sides),
                drift=sum(bool(s.get("drifted")) for s in sides),
                chain_drift=int(bool(sides[1].get("drifted"))),
                site_start=sides[1].get("start"),
                site_end=sides[1].get("end"),
            )
            if n := r["line"]:
                region = f"{n - 10},{n + 11}p"
                cmd = f"sed -n {region} {PATH}"
                body = command(repo, env, "sed", "-n", region, PATH)
                notice = hook(repo, env, f"click-revisit-{r['step']}", cmd, body, note)
                found = json.loads(
                    command(repo, env, CLI, "lookup", f"{PATH}:{n}-{n + 1}", "--json")
                )
                asserted = any(x["reason"] == note for v in found["sites"] for x in v["raises"])
                event.update(
                    start=int(notice["start"]),
                    read=int(notice["delivered"]),
                    notice=int(notice["warn"]),
                    hook_exit=sum(notice["rc"]),
                    lookup=int(asserted),
                )
            rows.append(r | event)
    table(ROOT / "paper/click-links.csv", rows)
    print(
        "Link outcomes",
        Counter((r["first"], r["drift"], r.get("read"), r.get("lookup")) for r in rows),
    )


def extract(g, rev):
    archive = git(g, "archive", "--format=tar", rev, "src/click", "tests")
    texts = {}
    with tarfile.open(fileobj=io.BytesIO(archive)) as t:
        for entry in t:
            if entry.isdir():
                continue
            p = Path(entry.name)
            assert entry.isfile() and not p.is_absolute() and ".." not in p.parts
            assert entry.name not in texts and p.parts[0] in ("src", "tests")
            texts[entry.name] = t.extractfile(entry).read()
    return texts


def trial(files, venv, command, *args):
    with tempfile.TemporaryDirectory(prefix="click-dependence-") as d:
        root = Path(d).resolve()
        for name, body in files.items():
            p = root / name
            p.parent.mkdir(exist_ok=True, parents=True)
            p.write_bytes(body)
        try:
            r = restricted(venv, root, command, *args, timeout=30)
        except subprocess.TimeoutExpired:
            return {"error": "timeout"}
        if b"sandbox-exec:" in r.stderr:
            raise RuntimeError("sandbox unavailable")
        if r.returncode:
            return {"error": "exit " + str(r.returncode), "stderr": digest(r.stderr)}
        if command == PROBE:
            return dict(zip(("nested", "chained", "cleanup"), json.loads(r.stdout), strict=True))
        if b"\n__OUTCOME__" not in r.stdout:
            return {"error": "missing outcomes"}
        return json.loads(r.stdout.rsplit(b"\n__OUTCOME__", 1)[1])


def execute(g, venv, folder):
    assert preflight(venv) == "3.12.14"
    folder.mkdir(exist_ok=True, parents=True)
    output = []
    receipts = {}
    for r in calendar(g):
        files = extract(g, r["rev"])
        assert digest(files[PATH]) == r["source"]
        if not r["line"]:
            output.append(r)
            continue
        for mode in ["original", "swap"]:
            if mode == "swap":
                files[PATH] = toggle(files[PATH].decode())[2].encode()
            basis = identifier({k: digest(v) for k, v in files.items()})
            key = mode + "-" + basis
            stats = []
            for repeat in [0, 1]:
                dest = folder / (key + "-" + str(repeat) + ".json")
                if not dest.exists():
                    observations = trial(files, venv, PROBE)
                    tests = trial(files, venv, CHECK, "click", *TESTS)
                    write(dest, dict(basis=basis, mode=mode, probe=observations, tests=tests))
                result = get(dest)
                assert result["mode"] == mode and result["basis"] == basis
                stats.append(result)
            if key not in receipts:
                receipts[key] = dict(
                    first_step=r["step"], key=key, hashes=[identifier(s) for s in stats], data=stats
                )
            else:
                assert stats == receipts[key]["data"]
            if stats[0] != stats[1]:
                output.append(r | dict(mode=mode, basis=basis, status="unstable"))
                continue
            test = stats[0]["tests"]
            probe = stats[0]["probe"]
            outcomes = Counter(test.get("outcomes", {}).values())
            ok = test.get("exit") in (0, 1) and "error" not in probe
            output.append(
                r
                | dict(
                    mode=mode,
                    basis=basis,
                    status="ok" if ok else "error",
                    passed=outcomes["passed"],
                    failed=outcomes["failed"],
                    other=sum(outcomes.values()) - outcomes["passed"] - outcomes["failed"],
                    **{k: int(v) for k, v in probe.items() if isinstance(v, bool)},
                )
            )
        if r["step"] % 25 == 0:
            print(r["step"], len(receipts), "unique states", flush=True)
    table(ROOT / "paper/click-tests.csv", output)
    lines(ROOT / "paper/click-checks.jsonl", receipts.values())
    print(Counter((r["first"], r.get("mode"), r.get("status"), r.get("chained")) for r in output))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["calendar", "links", "tests"])
    p.add_argument("--mirror", type=Path, default=ROOT / ".cache/public/click.git")
    p.add_argument("--venv", type=Path)
    p.add_argument("--out", type=Path)
    a = p.parse_args()
    repo = a.mirror.resolve()
    if a.mode == "calendar":
        print(Counter(r["first"] for r in calendar(repo)))
    elif a.mode == "links":
        links(repo)
    else:
        execute(repo, a.venv.resolve(), a.out.resolve())
