"""L. Accumulate proposed release pointers on a chronological project prefix.

No checkout is passed to a model. Only operator-controlled Git and m3m operations
run here. Worktrees and profiles live in disposable directories.
"""

import argparse
import json
import re
import shlex
import subprocess
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git
from native_lab.world import command, isolated
from replay_lab.links import HUNK, source_path
from replay_lab.opening import assignments
from replay_lab.sources import RAW, repositories
from replay_lab.timeline import eligible, load
from replay_lab.validate import safety

from .collect import write
from .design import ROOT
from .endpoint import address, attempt, repair
from .handoff import copy_store
from .ranking import diff
from .routes import hook, prepare, windows
from .score import get, lines
from .workspace import CLI

LINKS = {"first": 1, "wider": 8}
CALENDAR = ROOT / "results/replay-stream.jsonl"
PTR = "Release {slot} changed this code. Check the tests at {short} and verify whether the behavior still applies."


def inventory():
    rows = [json.loads(line) for line in CALENDAR.read_text().splitlines()]
    writers = {r["slot"]: r for r in rows if r["role"] == "writer" and r["tree"] == "checked"}
    projects = defaultdict(list)
    for row in rows:
        if row["role"] == "reader" and row["tree"] == "checked":
            assert all(writers[s]["project"] == row["project"] for s in row["prior"])
            projects[row["project"]].append(row)
    rds = [r for items in projects.values() for r in items]
    assert len(rows) == 2000 and len(writers) == len(rds) == 952
    assert sum(len(r["prior"]) for r in rds) == 19398
    assert sum(not r["prior"] for r in rds) == 53
    needed = {}
    for name, items in sorted(projects.items()):
        full = max(items, key=lambda r: len(r["prior"]))["prior"]
        assert len(set(full)) == len(full)
        assert all(r["prior"] == full[: len(r["prior"])] for r in items)
        needed[name] = [writers[s] for s in full]
    assert sum(map(len, needed.values())) == 898
    return projects, needed


def text_ok(name):
    return (
        re.fullmatch(r"[\w./@+ -]+", name)
        and not name.startswith(("/", "-"))
        and not {".", "..", ".git"}.intersection(Path(name).parts)
        and name.rstrip() == name
    )


def opening(mirror, r):
    cells = []
    skips = defaultdict(int)
    for name in sorted(set(x for x in r["paths"] if source_path(x))):
        assert text_ok(name)
        p = diff(mirror, r, [name])
        hunk = next((m for line in p.split(b"\n") if (m := HUNK.match(line))), None)
        if not hunk:
            skips["unavailable"] += 1
            continue
        if b"\n--- /dev/null\n" in p:
            skips["new"] += 1
            continue
        parent = git(mirror, "show", r["landing"] + "^1:" + name)
        if not parent or b"\x00" in parent:
            skips["empty"] += 1
            continue
        try:
            parent.decode()
        except UnicodeDecodeError:
            skips["encoding"] += 1
            continue
        if git(mirror, "show", r["base"] + ":" + name) != parent:
            skips["different"] += 1
            continue
        size = len(parent.rstrip(b"\n").split(b"\n"))
        center = max(1, min(int(hunk[1]), size))
        cells.append(
            dict(
                path=name,
                old=int(hunk[1]),
                center=center,
                start=max(1, center - 10),
                end=center + 10,
                sha=digest(parent),
            )
        )
        if len(cells) == 3:
            break
    return cells, dict(skips)


def pickup(repo, env, scope, writers):
    result = subprocess.run(
        [CLI, "lookup", scope, "--json"],
        cwd=repo,
        env=env,
        text=True,
        capture_output=True,
        timeout=120,
    )
    if result.returncode:
        raise RuntimeError(f"Rejected lookup {scope} ({result.returncode})")
    matches = {s["reason"] for point in json.loads(result.stdout)["sites"] for s in point["raises"]}
    return sorted(writers[m] for m in matches)


def seen(text, writers):
    return sorted(k for msg, k in writers.items() if msg in text)


def check_blob(content, expected, ident):
    """Accept only literal Git ident expansion, checked against the exact stored bytes."""
    assert re.fullmatch(r"[0-9a-f]{40}", ident)
    keyword = f"$Id: {ident} $".encode()
    count = content.count(keyword)
    assert count and digest(content.replace(keyword, b"$Id$")) == expected
    return dict(object_id=ident, occurrences=count, checkout_sha=digest(content))


def check_read(repo, env, cell):
    name = cell["path"]
    p = repo / name
    assert p.resolve() == p and p.is_file()
    content = p.read_bytes()
    if digest(content) != cell["sha"]:
        attr = command(repo, env, "git", "check-attr", "ident", "--", name).strip()
        assert attr == name + ": ident: set"
        blob = command(repo, env, "git", "rev-parse", "HEAD:" + name).strip()
        expansion = check_blob(content, cell["sha"], blob)
        assert cell.setdefault("git_ident", expansion) == expansion
    else:
        assert "git_ident" not in cell


def inspect(repo, env, written, cells):
    status = json.loads(command(repo, env, CLI, "status", "--json"))
    assert len(written) == status["proposed"]["count"]
    records = {}
    for r in status["proposed"]["entries"]:
        k = written[r["reason"]]
        assert k not in records
        sides = r["sides"]
        records[k] = dict(
            total=len(sides),
            drift=sum(bool(s.get("drifted")) for s in sides),
            unresolved=sum(s["resolution"] != "resolved" for s in sides),
        )
    assert len(records) == len(written)
    measures = []
    for index, cell in enumerate(cells):
        name = cell["path"]
        check_read(repo, env, cell)
        args = ["sed", "-n", str(cell["start"]) + "," + str(cell["end"]) + "p", name]
        reply = command(repo, env, *args)
        assert reply
        event = {}
        result = hook(repo, env, "release-" + str(index), shlex.join(args), reply, detail=event)
        assert result["rc"] == [0, 0]
        scope = f"{name}:{cell['start']}-{cell['end']}"
        measures.append(
            dict(
                read=seen(event["read"], written),
                startup=seen(event["opening"], written),
                lookup=pickup(repo, env, scope, written),
                full=pickup(repo, env, name, written),
                warning=result["warn"],
                chars=len(event["read"]),
                header=len(event["opening"]),
            )
        )
    return dict(status=records, unsettled=status["unsettled_endpoints"]["count"], probes=measures)


def install(repo, env, mirror, w, locations, *, client=CLI, timeout=50, receipt=None):
    msg = PTR.format(slot=w["slot"], short=w["commit"][:11])
    trace = dict(spans=address(locations), written=False, registered=[], tag=digest(msg.encode()))

    def offer(spans, step):
        try:
            return attempt(repo, env, client, spans, msg, timeout=timeout)
        except RuntimeError as exc:
            # The plural form for a batch over the quote limit is another
            # explicit refusal, with no write. Use the same single retry.
            refusal = re.match(
                r"Error: the selections quote ([0-9]+) bytes together, over the "
                r"65536 bytes one mem may quote, so nothing was written\.",
                str(exc),
            )
            if not refusal or int(refusal[1]) <= 65536:
                raise
            trace[step + "_oversize"] = int(refusal[1])
            return None

    for name in set(p for p, _, _ in locations):
        p = repo / name
        assert p.resolve() == p and p.is_file()
        assert git(mirror, "show", w["commit"] + ":" + name) == p.read_bytes()
    link = offer(locations, "first")
    if not link and locations:
        locations = repair(repo, locations)
        trace["retry"] = address(locations)
        link = offer(locations, "retry")
    if link:
        if receipt is not None:
            receipt.update(link)
        trace.update(registered=address(locations), written=True, adjusted=len(link["adjusted"]))
    return msg, trace


def replica(source, scratch):
    env = isolated(scratch)
    p = Path(source["M3M_STORE"])
    if p.exists():
        copy_store(p, Path(env["M3M_STORE"]))
    return env


def run_project(name, mirror, readers, writers, past, starts):
    tested = set()
    for e in readers + writers:
        rev = e["commit"]
        if rev not in tested:
            assert safety(mirror, rev) == "checked"
            tested.add(rev)
    files = set()
    scheduled = defaultdict(list)
    for r in readers:
        item = starts[r["id"]]
        assert name == item["repo"] and item["base"] == r["commit"]
        n = len(r["prior"])
        assert [w["slot"] for w in writers[:n]] == r["prior"]
        assert all(eligible(past[w["id"]], item) for w in writers[:n])
        cells, skips = opening(mirror, item)
        scheduled[n].append((r, cells, skips))
        files.update(c["path"] for c in cells)
    chosen = {}
    for w in writers:
        item = past[w["id"]]
        assert w["commit"] == item["landing"]
        polys = windows(mirror, item)[:8]
        chosen[w["id"]] = polys
        files.update(p for p, _, _ in polys)
    assert all(text_ok(n) for n in files)
    out = dict(project=name, writers=[], readers=[])
    with tempfile.TemporaryDirectory(prefix="release-prefix-") as tmp:
        root = Path(tmp).resolve()
        rev = readers[0]["commit"]
        basic = {n for n in files if " " not in n}
        repo, g = prepare(root, mirror, basic, rev)
        g("config", "maintenance.auto", "false")
        if basic != files:
            (repo / ".git/info/sparse-checkout").write_text(
                "".join("/" + n + "\n" for n in sorted(files))
            )
            g("read-tree", "-mu", "HEAD")
        profiles = {k: isolated(root / k) for k in LINKS}
        applied = {k: {} for k in LINKS}
        for n in range(len(writers) + 1):
            if n:
                w = writers[n - 1]
                if n > 1:
                    g("merge-base", "--is-ancestor", writers[n - 2]["commit"], w["commit"])
                g("checkout", "-qB", "main", w["commit"])
                record = dict(id=w["id"], slot=w["slot"], commit=w["commit"])
                for policy, size in LINKS.items():
                    message, trace = install(
                        repo, profiles[policy], mirror, w, chosen[w["id"]][:size]
                    )
                    if trace["written"]:
                        assert message not in applied[policy]
                        applied[policy][message] = w["slot"]
                    record[policy] = trace
                out["writers"].append(record)
            for r, cells, skips in scheduled[n]:
                if n:
                    g("merge-base", "--is-ancestor", writers[n - 1]["commit"], r["commit"])
                g("checkout", "-qB", "main", r["commit"])
                row = dict(id=r["id"], index=n, commit=r["commit"], cells=cells, skipped=skips)
                with tempfile.TemporaryDirectory(dir=root) as scratch:
                    for policy in LINKS:
                        env = replica(profiles[policy], Path(scratch) / policy)
                        row[policy] = inspect(repo, env, applied[policy], cells)
                out["readers"].append(row)
                if len(readers) >= 60 and len(out["readers"]) % 20 == 0:
                    print(name, len(out["readers"]), "of", len(readers), flush=True)
    return out


def replay(out, workers, only):
    out.mkdir(exist_ok=True, parents=True)
    projects, needed = inventory()
    history = load(RAW)
    past = {r["id"]: r for r in history}
    starts = {r["id"]: r for r in assignments(RAW, history)}
    mirrors = {name: path.resolve() for name, path, _ in repositories(RAW)}
    all_names = sorted(projects, key=lambda name: (-len(projects[name]), name))
    requested = only or all_names

    def one(name):
        f = out / (name.replace("/", "__") + ".json")
        if not f.exists():
            print("Begin", name, len(projects[name]), flush=True)
            try:
                answer = run_project(
                    name, mirrors[name], projects[name], needed[name], past, starts
                )
            except Exception as exc:
                print("Check", name, type(exc).__name__, str(exc)[:175], flush=True)
                raise
            write(f, answer)
        value = get(f)
        assert value["project"] == name and len(value["readers"]) == len(projects[name])
        assert [v["id"] for v in value["writers"]] == [v["id"] for v in needed[name]]
        print("Complete", name, len(value["readers"]), flush=True)
        return value

    with ThreadPoolExecutor(max_workers=workers) as pool:
        raw = list(pool.map(one, requested))
    if not only:
        assert sum(len(r["readers"]) for r in raw) == 952
        lines(ROOT / "paper/accumulation.jsonl", sorted(raw, key=lambda x: x["project"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--workers", type=int, choices=[1, 2, 3], default=1)
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    replay(args.out.resolve(), args.workers, args.only)
