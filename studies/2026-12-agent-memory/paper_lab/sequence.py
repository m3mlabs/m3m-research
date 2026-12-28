"""Project the 24 tests on the complete first-parent paths through the last later opening."""

import argparse
import tempfile
import textwrap
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from replay_lab.validate import safety

from .after_diagnosis import ADAPTED
from .after_plan import frame, source
from .choice_checks import END, START
from .collect import write
from .effects import DEST, bundle, lines_of
from .packets import tag
from .real import population
from .routes import prepare
from .score import get, lines


def programs(cases):
    scripts = {}
    for case in cases:
        if "number" not in case:
            continue
        n = case["number"]
        code = source(n)
        assert tag(code) == case["probe"]
        scripts[n] = code
        if n in ADAPTED:
            scripts[-n] = START + textwrap.indent(ADAPTED[n], "    ") + END
    assert len(scripts) == len(set(scripts.values())) == 28
    return scripts


def enroll(cases, items):
    by_repo = bundle(cases, lambda t: t["repo"])
    for repo, group in sorted(by_repo.items()):
        checks = [r for r in group if "number" in r]
        if not checks:
            continue
        mirror = items[group[0]["id"]]["mirror"]
        start = min(r["end"] for r in checks)
        terminal = max(group, key=lambda r: r["start"])
        end = terminal["start"]
        anchors = {}
        for r in group:
            for field, key in [("start", "base"), ("end", "landing")]:
                current = (r[key], r["environment"])
                assert anchors.setdefault(r[field], current) == current
        raw = git(
            mirror,
            "log",
            "--first-parent",
            "--format=%H %ct %P",
            "-n",
            str(end - start + 1),
            terminal["base"],
        )
        chain = list(reversed(raw.decode().splitlines()))
        assert len(chain) == end - start + 1
        last = None
        for step, line in enumerate(chain, start):
            head, ts, parent, *_ = line.split()
            if last:
                assert parent == last
            last = head
            if step in anchors:
                assert head == anchors[step][0]
            closest = min(anchors, key=lambda i: (abs(i - step), i))
            active = sorted(r["number"] for r in checks if r["end"] <= step)
            yield dict(
                repo=repo,
                step=step,
                head=head,
                parent=parent,
                time=int(ts),
                anchor=closest,
                environment=anchors[closest][1],
                active=active,
            )


def inspect(parent, workers):
    folder = parent / "sequence" / "safety"
    folder.mkdir(parents=True, exist_ok=True)
    items = population()
    cases = lines_of("after-frame")
    assert list(frame(items)) == cases
    scripts = programs(cases)
    sequence = list(enroll(cases, items))
    assert len(sequence) == len({r["head"] for r in sequence}) == 7205
    assert sum(len(x["active"]) for x in sequence) == 22237
    mirrors = {v["meta"]["repo"]: v["mirror"] for v in items.values()}

    def check(job):
        dest = folder / (job["head"] + ".json")
        if not dest.exists():
            write(dest, dict(**job, tree=safety(mirrors[job["repo"]], job["head"])))
        saved = get(dest)
        assert all(saved[k] == v for k, v in job.items())
        return saved

    with ThreadPoolExecutor(workers) as pool:
        out = []
        for i, v in enumerate(pool.map(check, sequence), 1):
            out.append(v)
            if i % 250 == 0 or i == len(sequence):
                print(i, "of", len(sequence), flush=True)
    print("Unchecked", sum(v["tree"] != "checked" for v in out))
    lines(DEST / "sequence.jsonl", out)
    lines(
        DEST / "sequence-programs.jsonl",
        [dict(code=n, digest=tag(program)) for n, program in sorted(scripts.items())],
    )


def checkout(path, mirror, revision):
    assert revision["tree"] == "checked"
    repo, g = prepare(path, mirror, set(), revision["head"])
    g("config", "maintenance.auto", "false")
    g("sparse-checkout", "disable")
    assert not any(t.startswith("S ") for t in g("ls-files", "-t").splitlines())
    assert g("rev-parse", "HEAD").strip() == revision["head"]
    return repo, g


def advance(g, row):
    assert row["tree"] == "checked"
    g("checkout", "-qB", "main", row["head"])
    assert g("rev-parse", "HEAD").strip() == row["head"]
    assert g("rev-parse", "HEAD^1").strip() == row["parent"]


def verify():
    items = population()
    cases = lines_of("after-frame")
    assert list(frame(items)) == cases
    planned = list(enroll(cases, items))
    sequence = lines_of("sequence")
    for x, y in zip(planned, sequence, strict=True):
        assert x.keys() | {"tree"} == y.keys() and all(x[k] == y[k] for k in x)
    scripts = programs(cases)
    assert {r["code"]: r["digest"] for r in lines_of("sequence-programs")} == {
        n: tag(t) for n, t in scripts.items()
    }
    return items, cases, sequence, scripts


def rehearse():
    items, _, sequence, _ = verify()
    mirrors = {v["meta"]["repo"]: v["mirror"] for v in items.values()}
    for project, chain in bundle(sequence, lambda v: v["repo"]).items():
        with tempfile.TemporaryDirectory() as folder:
            checks = [r for r in chain if r["tree"] == "checked"]
            _, g = checkout(Path(folder).resolve(), mirrors[project], checks[0])
            for row in (checks[1], checks[-1]):
                advance(g, row)
                assert not g("status", "--porcelain", "--untracked-files=no")
            print(project, len(checks))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, type=Path)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    if args.check:
        rehearse()
    else:
        inspect(args.root.resolve(), args.workers)
