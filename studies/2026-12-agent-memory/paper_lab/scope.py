"""Replay a single release in isolation. All participants here are CLI invocations."""

import argparse
import json
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git
from native_lab.world import isolated
from replay_lab.sources import RAW, repositories
from replay_lab.validate import safety

from .accumulation import PTR, inspect, replica, text_ok
from .collect import write
from .design import ROOT
from .endpoint import attempt
from .routes import prepare
from .score import get, lines
from .workspace import CLI


def parse(name):
    path, span = name.rsplit(":", 1)
    left, right = map(int, span.split("-"))
    assert text_ok(path) and 1 <= left <= right
    return path, left, right


def enroll(view):
    writers = {w["slot"]: w for w in view["writers"]}
    groups = defaultdict(dict)
    for r in view["readers"]:
        dropped = {k for p in r["first"]["probes"] for k in p["read"]}
        dropped -= {k for p in r["wider"]["probes"] for k in p["read"]}
        for i, q in enumerate(r["wider"]["probes"]):
            assert set(q["read"]) <= set(q["lookup"])
            for k in q["lookup"]:
                picks = ["wider"]
                if k in dropped and k in r["first"]["probes"][i]["read"]:
                    picks += ["first"]
                    picks += [
                        "single_" + str(j) for j in range(len(writers[k]["wider"]["registered"]))
                    ]
                for pick in picks:
                    groups[k, pick].setdefault(r["id"], []).append(i)
    return groups


def far(cell, size):
    a, b = cell["start"], min(size, cell["end"])
    width = b - a + 1
    assert 1 <= a <= b <= size
    if max(a - 1, size - b) < width:
        return None
    start = 1 if a - 1 >= size - b else size - width + 1
    end = start + width - 1
    assert end < a or b < start
    return dict(cell, start=start, end=end)


def one_message(key, which, w, visits, readers, root, repo, g, mirror):
    if which.startswith("single"):
        registered = [w["wider"]["registered"][int(which.split("_")[1])]]
    else:
        registered = w[which]["registered"]
    assert registered
    spans = list(map(parse, registered))
    g("checkout", "-qB", "main", w["commit"])
    for filename, a, b in spans:
        p = repo / filename
        assert p.is_file() and p.resolve() == p
        assert p.read_bytes() == git(mirror, "show", w["commit"] + ":" + filename)
    msg = PTR.format(slot=w["slot"], short=w["commit"][:11])
    assert digest(msg.encode()) == w["wider"]["tag"]
    env = isolated(root / "single")
    success = attempt(repo, env, CLI, spans, msg)
    for task, seq in visits.items():
        row = readers[task]
        assert key in row["wider"]["status"]
        common = dict(
            id=task,
            slot=key,
            policy=which,
            registered=registered,
            writer=w["commit"],
            reader=row["commit"],
            ok=bool(success),
        )
        if not success:
            for pos in seq:
                yield dict(**common, index=pos)
            continue
        g("merge-base", "--is-ancestor", w["commit"], row["commit"])
        g("checkout", "-qB", "main", row["commit"])
        for pos in seq:
            cell = row["cells"][pos]
            content = (repo / cell["path"]).read_bytes()
            assert digest(content) == cell["sha"]
            size = content.count(b"\n") + int(not content.endswith(b"\n"))
            test = far(cell, size)
            cells = [cell] if test is None else [cell, test]
            with tempfile.TemporaryDirectory(dir=root) as tmp:
                local = replica(env, Path(tmp) / "profile")
                result = inspect(repo, local, {msg: key}, cells)
            yield dict(
                **common,
                index=pos,
                size=size,
                sha=cell["sha"],
                probe=cell,
                comparator=test,
                status=result["status"][key],
                checks=result["probes"],
            )


def trial(view, mirror):
    jobs = enroll(view)
    if not jobs:
        return []
    writers = {w["slot"]: w for w in view["writers"]}
    readers = {r["id"]: r for r in view["readers"]}
    files = {c["path"] for r in view["readers"] for c in r["cells"]}
    files.update(parse(v)[0] for w in view["writers"] for v in w["wider"]["spans"])
    assert all(text_ok(n) for n in files)
    needed = {writers[k]["commit"] for k, _ in jobs}
    needed.update(readers[x]["commit"] for tasks in jobs.values() for x in tasks)
    for rev in needed:
        assert safety(mirror, rev) == "checked"
    evidence = []
    with tempfile.TemporaryDirectory(prefix="one-release-") as tmp:
        root = Path(tmp).resolve()
        basic = {p for p in files if " " not in p}
        repo, g = prepare(root, mirror, basic, view["readers"][0]["commit"])
        g("config", "maintenance.auto", "false")
        if basic != files:
            (repo / ".git/info/sparse-checkout").write_text(
                "".join("/" + name + "\n" for name in sorted(files))
            )
            g("read-tree", "-mu", "HEAD")
        for (k, which), visits in jobs.items():
            with tempfile.TemporaryDirectory(dir=root) as home:
                evidence.extend(
                    one_message(k, which, writers[k], visits, readers, Path(home), repo, g, mirror)
                )
            if len(evidence) >= 40 and len(evidence) % 20 == 0:
                print(view["project"], len(evidence), flush=True)
    return evidence


def replay(folder, workers, only):
    views = [json.loads(s) for s in (ROOT / "paper/accumulation.jsonl").read_text().splitlines()]
    assert len(views) == 51
    count = sum(
        len(ids)
        for v in views
        for (_, role), visits in enroll(v).items()
        if role == "wider"
        for ids in visits.values()
    )
    assert count == 955
    folder.mkdir(parents=True, exist_ok=True)
    mirrors = {k: path.resolve() for k, path, _ in repositories(RAW)}

    def one(v):
        name = v["project"]
        if only and name not in only:
            return []
        dest = folder / (name.replace("/", "__") + ".json")
        if not dest.exists():
            amount = sum(len(ids) for visits in enroll(v).values() for ids in visits.values())
            if amount:
                print("Start", name, amount, flush=True)
            try:
                res = trial(v, mirrors[name])
                assert len(res) == amount
            except Exception as exc:
                print("Inspect", name, type(exc).__name__, str(exc)[:160], flush=True)
                raise
            write(dest, res)
        return get(dest)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        groups = list(pool.map(one, sorted(views, key=lambda v: -len(enroll(v)))))
    records = sorted(
        [q for g in groups for q in g], key=lambda x: (x["id"], x["index"], x["slot"], x["policy"])
    )
    if not only:
        assert sum(r["policy"] == "wider" for r in records) == count
        lines(ROOT / "paper/scope.jsonl", records)
    print("Records", len(records), "refusals", sum(not r["ok"] for r in records))


def checks():
    for size in range(1, 45):
        for anchor in range(1, size + 1):
            lo = max(1, anchor - 10)
            hi = min(size, anchor + 10)
            c = dict(start=lo, end=anchor + 10)
            w = hi - lo + 1
            possible = [j for j in range(1, size - w + 2) if j > hi or j + w <= lo]
            cmp = far(c, size)
            if not possible:
                assert cmp is None
            else:
                assert cmp["start"] == max(possible, key=lambda x: abs(x - lo))
                assert cmp["end"] - cmp["start"] + 1 == w
    print("Short files and ties verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path)
    p.add_argument("--only", nargs="+")
    p.add_argument("--workers", type=int, choices=[1, 2], default=1)
    a = p.parse_args()
    checks()
    if a.out:
        replay(a.out.resolve(), a.workers, a.only)
