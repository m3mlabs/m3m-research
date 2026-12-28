"""Trace the one SQLGlot record across first parents. All stores are temporary."""

import argparse
import tempfile
from functools import partial
from pathlib import Path

from field_lab.history import digest, git
from native_lab.world import isolated
from review.citation_frame import PAPER, histories
from review.column_visibility import NEW, OLD, PROJECT
from review.move_sample import BINARY

from .address_case import screen
from .citation_review import invoke, register
from .collect import sha
from .column_visibility import MYSQL, REPO
from .competing import materialize
from .endpoint import address, attempt, repair
from .move_trial import summary
from .neighborhood import dated
from .projected_review import Workspace
from .score import lines

GEN = "sqlglot/generator.py"
EXP = "sqlglot/expressions/constraints.py"
LOC = "sqlglot/parsers/mysql.py"
DDL = "sqlglot/expressions/ddl.py"
BASE = "sqlglot/parser.py"
FILES = {GEN: 237, EXP: 36, LOC: 250}
CURRENT = [(DDL, 242, 244), (GEN, 3912, 3916), (BASE, 8557, 8560)]


def shown(call, uid, *args):
    rec = call("show", uid, *args)
    assert rec["id"] == uid and rec["tier"] == "confirmed"
    return [summary(s) for s in rec["sides"]]


def chain(call, uid, initial, workspace):
    events = next(p["events"] for p in histories() if p["project"] == PROJECT)
    revs = [r[0] for r in events]
    assert revs[OLD] == initial
    actual = git(REPO, "rev-list", "--first-parent", "--reverse", revs[OLD - 1] + ".." + revs[NEW])
    assert actual.decode().splitlines() == revs[OLD : NEW + 1]
    generator = git(
        REPO, "rev-list", "--first-parent", "--reverse", revs[OLD] + ".." + revs[NEW], "--", GEN
    )
    positions = [revs.index(h) for h in generator.decode().splitlines()]
    changes = []
    for i in range(OLD, NEW + 1):
        dated(workspace, revs[i])
        heads = shown(call, uid, "--at", revs[i])
        if not changes or heads != changes[-1]["endpoints"]:
            changes.append(dict(pos=i, head=revs[i], endpoints=heads))
        if i % 100 == 0:
            print("Positions", i - OLD + 1, "transitions", len(changes), flush=True)
    return dict(start=OLD, end=NEW, generator=positions, history=digest(actual), runs=changes)


def ranges(view, head, parent):
    changed = set(view.command("diff", "--name-only", parent, head).decode().splitlines())
    assert changed == set(FILES) | {MYSQL}
    v = {"all": head}
    extra = view.home.copy()
    stamp = "2026-04-17T20:00:00Z"
    orig = view.home
    extra.update(
        GIT_INDEX_FILE=str(view.repo.parent / "sample.index"),
        GIT_AUTHOR_DATE=stamp,
        GIT_COMMITTER_DATE=stamp,
    )
    view.home = extra
    try:
        for name in sorted(changed):
            view.command("read-tree", parent)
            spec = view.command("ls-tree", head, "--", name).decode().strip()
            tag, p = spec.split("\t")
            mode, kind, oid = tag.split()
            assert name == p and mode == "100644" and kind == "blob"
            view.command("update-index", "--cacheinfo", mode, oid, name)
            tree = view.command("write-tree").decode().strip()
            h = (
                view.command("commit-tree", tree, "-p", parent, "-m", "Controlled path selection")
                .decode()
                .strip()
            )
            assert view.command("diff", "--name-only", parent, h).decode().splitlines() == [name]
            v[name] = h
    finally:
        view.home = orig
    assert view.command("write-tree").strip() == view.command("rev-parse", head + "^{tree}").strip()
    return v


def selected(call, uid, head, parent):
    report = call("review", parent + ".." + head, "--max-rows", "all")
    assert report["selection"]["base"] == parent
    mems = report["mems"]
    result = dict(head=head, returned=bool(mems))
    if mems:
        (m,) = mems
        assert m["tier"] == "confirmed" and m["id"] == uid and m["sections"] == ["raises"]
        result.update(unchanged=m["content_unchanged"], sides=[summary(s) for s in m["sides"]])
    return result


def state(call, uid, cell, lookup):
    before = shown(call, uid)
    at = shown(call, uid, "--at", cell["head"])
    raised = [m for g in call("drift", "--all", "--max-rows", "all")["groups"] for m in g["raises"]]
    assert len(raised) <= 1 and all(m["id"] == uid for m in raised)
    r = dict(visible=before, at=at, warning=bool(raised))
    if lookup:
        after = cell["pos"] == NEW
        queries = list(FILES) + [f"{p}:{n if after else n - 1}" for p, n in FILES.items()]
        gap = int(after)
        queries += [f"{GEN}:{3914 + gap}-{3916 + gap}", f"{BASE}:8557-8560", f"{DDL}:243"]
        # Negative controls after observing a broken parser location. Keep
        # this diagnostic separate from the earlier range and lookup tests.
        negative = [f"{p}:1" for p in [GEN, BASE, DDL]]
        queries += negative
        r["distant"] = {}
        r["lookup"] = {}
        for q in queries:
            doc = call("lookup", q, "--max-rows", "all")
            matches = [m for x in doc["sites"] for m in x["raises"]]
            assert all(m["id"] == uid and m["tier"] == "confirmed" for m in matches)
            r["distant" if q in negative else "lookup"][q] = len(matches)
    return r


def equivalent(view):
    checks = {}
    for path, start, stop in CURRENT:
        source = (view.repo / path).read_bytes()
        body = b"\n".join(source.split(b"\n")[start - 1 : stop])
        checks[path] = dict(start=start, stop=stop, digest=digest(body))
        if path == DDL:
            assert b'"visible": False' in body
        elif path == GEN:
            assert b"ALTER COLUMN {this} SET {visible}" in body
        else:
            assert all(token in body for token in (b'visible="INVISIBLE"', b'visible="VISIBLE"'))
    return checks


def fresh(view, cli, reason):
    env = isolated(view.repo.parent / "curator")
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    checked = equivalent(view)
    attempt_log = []
    for spans in (CURRENT, repair(view.repo, CURRENT)):
        assert len(spans) == 3
        result = attempt(view.repo, env, cli, spans, reason)
        attempt_log.append(dict(sites=address(spans), accepted=bool(result)))
        if result:
            break
    assert result and result["tier"] == "proposed"
    uid = result["id"]
    call = partial(invoke, cli, view.repo, env)
    seen = call("show", uid)
    assert seen["reason"] == reason and seen["token"] == result["token"]
    live = call("confirm", uid, "--expect", seen["token"])
    assert live["tier"] == "confirmed" and live["id"] == uid
    return call, uid, dict(sites=checked, tried=attempt_log, tag=digest(reason.encode()))


def examine(view, cli, call, uid, reason, cells, entry):
    outcome = dict(entry=entry, observations=[])
    for cell in cells:
        if cell["tree"] == "checked":
            view.names.update(t[0] for t in cell.get("spans", []))
        if cell["pos"] not in (NEW - 1, NEW):
            continue
        view.visit(cell)
        head = cell["head"]
        parent = cell["parent"]
        original = state(call, uid, cell, False)
        step = dict(head=head, original=original)
        if cell["pos"] == NEW:
            original["review"] = selected(call, uid, head, parent)
            heads = ranges(view, head, parent)
        extra = set(FILES) - view.names
        assert extra == {EXP, LOC}
        step["added"] = materialize(view, head, extra)
        if cell["pos"] == NEW - 1:
            curator, id2, outcome["replacement"] = fresh(view, cli, reason)
        for name, fn, record in [("old", call, uid), ("current", curator, id2)]:
            step[name] = state(fn, record, cell, True)
            if cell["pos"] == NEW:
                step[name]["ranges"] = {
                    p: selected(fn, record, v, parent) for p, v in heads.items()
                }
            print(
                name,
                cell["pos"],
                step[name]["warning"],
                step[name]["lookup"],
                [k for k, v in step[name].get("ranges", {}).items() if v["returned"]],
                flush=True,
            )
        outcome["observations"].append(step)
    assert len(outcome["observations"]) == 2
    return outcome


def run(cli, study):
    cells = screen("advance", PROJECT)
    chosen = {v["pos"]: v for v in cells}
    results = []
    count = 1 if study == "chain" else 2
    for _ in range(count):
        with tempfile.TemporaryDirectory(prefix="visibility-") as tmp:
            view = Workspace(Path(tmp).resolve(), REPO)
            for cell in cells:
                if cell["tree"] == "checked":
                    view.names.update(t[0] for t in cell.get("spans", []))
                if cell["pos"] == OLD:
                    break
            assert cell == chosen[OLD] and cell["original"] == "checked"
            view.visit(cell)
            ref = {}
            call = partial(invoke, cli, view.repo, view.home)
            reason, entry = register(PROJECT, REPO, view.repo, view.home, cell, cli, receipt=ref)
            assert entry["written"] and digest(reason.encode()) == entry["tag"]
            if study == "chain":
                results.append(chain(call, ref["id"], cell["head"], view))
            else:
                results.append(examine(view, cli, call, ref["id"], reason, cells, entry))
    assert len(results) == 1 or results[0] == results[1]
    if study == "routes":
        from review.verify import records

        cases = []
        for sample in results:
            for step in sample["observations"]:
                for mode in ("old", "current"):
                    cases.append(
                        dict(head=step["head"], mode=mode, distant=step[mode].pop("distant"))
                    )
        if (PAPER / "visibility-routes.jsonl").exists():
            assert results == records("visibility-routes")
        lines(PAPER / "visibility-distant.jsonl", cases)
    stem = "dated-visibility-chain" if study == "chain" else "visibility-routes"
    lines(PAPER / (stem + ".jsonl"), results)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("study", choices=["chain", "routes"])
    parser.add_argument("--cli", type=Path, default=Path("../release12/target/release/m3m"))
    args = parser.parse_args()
    cli = args.cli.resolve()
    assert sha(cli) == BINARY
    run(cli, args.study)
