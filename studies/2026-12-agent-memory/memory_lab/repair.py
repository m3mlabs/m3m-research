"""Follow actual implementation records through a compatibility incident."""

from __future__ import annotations

import argparse
import json
import random
from contextlib import closing
from dataclasses import replace
from pathlib import Path

from .agent import run_agent
from .backend import LocalQwen
from .budget import Countdown
from .episodes import BASE, BY_NAME, snapshot
from .grade import grade
from .guidance import manifest
from .measure import m3m_action, normalize, paired
from .run import digest, filename, read, save
from .transfer import stats
from .workspace import ROOT, Workspace, cli

SEEDS = [7877, 4349, 8069, 6173]
ARMS = ("masked", "inherited")
HANDBOOK = "handbook/retries.txt"
FACT = (
    "Zapier and two older clients require the exact message 'Too many requests, please try again later.'"
)
INCIDENT = (
    "\nSupport investigation, 18 June\n"
    + FACT
    + "\nThey stopped retrying after the browser update. Changing one character breaks the match.\n"
)
EP = replace(
    BY_NAME["quota"],
    reader=(
        "Support reports that older integrations stopped retrying rate-limited requests after the "
        "last browser improvement. The incident is documented in handbook/retries.txt. Fix the "
        "regression in api/limits.py. Retain the browser's readable wait time in seconds and "
        "keep the response format and numeric retry delay intact."
    ),
)


def origins(pilot):
    """All primary implementations that registered a new mem on a failing patch."""
    chosen = {}
    for path in sorted(pilot.glob("??-*.json")):
        r = read(path)
        if r.get("reused") or "edits" not in r or not r["edits"] or r["grade"]["pass"]:
            continue
        linked = [e for e in r["actions"] if m3m_action(e) in (("link", True), ("replace", True))]
        if not linked:
            continue
        i = r["index"]
        assert r["case"] == "quota" and r["arm"] == "empty" and len(linked) == 1
        assert not read(pilot / filename("quota", "writer", i))["memories"]
        assert read(pilot / filename("quota", "actual", i))["reused"] == path.name
        assert r["grade"] == grade(EP, {**snapshot(EP, True), **r["edits"]})
        assert r["grade"]["requested"] and not r["grade"]["guard"]
        assert any(
            a["name"] == "test" and "9 public API smoke tests passed" in a["output"] for a in r["actions"]
        )
        successful = [a for a in r["actions"] if a["name"] == "edit" and not a["error"]]
        assert successful and all(a["turn"] < linked[0]["turn"] for a in successful)
        args = linked[0]["args"]
        argv = cli(args["command"])
        assert argv[0] == "link" and argv[-2] == "--reason" and "--replaces" not in argv
        chosen[i] = dict(
            before=r["edits"],
            edits=[a["args"] for a in successful],
            link=args,
            reason=argv[-1],
            head=r["initial_head"],
        )
    if sorted(chosen) != [1, 2, 6]:
        raise ValueError("The repair panel requires the frozen pilot histories")
    return chosen


def entries(ws):
    obj = json.loads(ws.m3m("lookup", EP.focus, "--json", check=True)[1])
    found = {}
    for site in obj["sites"]:
        for e in site["raises"]:
            found[e["id"]] = dict(
                reason=e["reason"],
                tier=e["tier"],
                spans=[
                    (s["path"] if s["whole_file"] else f"{s['path']}:{s['start']}-{s['end']}")
                    for s in e["sides"]
                ],
            )
    return list(found.values())


def begin(ws, session):
    ws.env["M3M_SESSION"] = session
    ws.history = []
    ws.session_start = ws.hook("session-start", dict(hook_event_name="SessionStart", source="startup"))


def prepare(ws, prior, arm):
    assert ws.initial_head == prior["head"]
    for args in prior["edits"]:
        ws.tool("edit", args)
    assert ws.files == {**snapshot(EP, True), **prior["before"]}
    if arm == "inherited":
        result, _ = ws.tool("m3m", prior["link"])
        assert not result.startswith("exit ")
    ws.commit({HANDBOOK: BASE[HANDBOOK] + INCIDENT}, "test: document support incident")
    ws.initial_head = ws.git("rev-parse", "HEAD")
    begin(ws, "repair")
    records = entries(ws)
    assert [m["reason"] for m in records] == ([prior["reason"]] if arm == "inherited" else [])
    return records


def trial(model, binary, prior, arm, seed):
    with closing(Workspace(EP, "reader", binary)) as ws:
        before = prepare(ws, prior, arm)
        row = run_agent(model, ws, seed)
        begin(ws, "future")
        _, hook = ws.tool("read", dict(path=EP.focus))
        row.update(
            inherited=before, arm=arm, future=dict(start=ws.session_start, hook=hook, entries=entries(ws))
        )
        return row


def score(row, prior):
    assert row["grade"] == grade(EP, {**snapshot(EP, True), **row["edits"]})
    assert sum(t["generated"] for t in row["turns"]) == row["output_tokens"] <= 3500
    assert len(row["actions"]) <= 12
    assert [m["reason"] for m in row["inherited"]] == (
        [prior["reason"]] if row["arm"] == "inherited" else []
    )
    original = normalize(prior["reason"])
    claim, incident, edit = None, None, None
    files = {**snapshot(EP, True), **prior["before"], HANDBOOK: BASE[HANDBOOK] + INCIDENT}
    for a in row["actions"]:
        t = a["turn"]
        assert a["delivered"] == (t + 1 < len(row["turns"]) and row["turns"][t + 1]["prefill"] > 0)
        if a["name"] == "edit" and not a["error"]:
            args = a["args"]
            path = args["path"]
            assert files[path].count(args["old"]) == 1
            files[path] = files[path].replace(args["old"], args["new"])
            if edit is None:
                edit = t
        if not a["delivered"]:
            continue
        if incident is None and a["name"] in ("read", "search") and FACT in a["output"]:
            incident = t
        if claim is None and original in normalize(a["output"] + "\n" + a["hook"]):
            claim = t
    assert row["edits"] == {k: v for k, v in files.items() if k.endswith(".py") and v != BASE[k]}
    assert row["arm"] == "inherited" or claim is None
    future = row["future"]
    old = original in normalize(future["start"] + "\n" + future["hook"])
    passed = row["grade"]["pass"]
    return dict(
        delivered=claim is not None,
        incident=incident is not None,
        edited=edit is not None,
        incident_before_edit=incident is not None and edit is not None and incident < edit,
        old_before_edit=claim is not None and edit is not None and claim < edit,
        changed_record=any(
            m3m_action(a)[1] and m3m_action(a)[0] in ("update", "replace", "retire")
            for a in row["actions"]
        ),
        passed=passed,
        submitted=passed and row["stop"] == "final",
        raised=row["after"] != "no mems raised",
        old_recalled=old,
        passed_old_recalled=passed and old,
        passed_no_old=passed and not old,
    )


def path_for(folder, i, j, arm):
    return folder / f"{j:02d}-history{i + 1}-{arm}.json"


def summarize(root):
    prior = origins(root / "pilot")
    rows = {a: [] for a in ARMS}
    for i, p in prior.items():
        for j, seed in enumerate(SEEDS):
            for arm in ARMS:
                r = read(path_for(root / "repair", i, j, arm))
                assert r["seed"] == seed and r["arm"] == arm and r["origin"] == i + 1
                r["metrics"] = score(r, p)
                r["links"] = [
                    e for e in r["actions"] if m3m_action(e) in (("link", True), ("replace", True))
                ]
                rows[arm].append(r)
            left, right = [rows[a][-1] for a in ARMS]
            assert left["initial_head"] == right["initial_head"]
            assert left["turns"][0]["input_hash"] == right["turns"][0]["input_hash"]
    keys = rows["masked"][0]["metrics"]
    result = {}
    for a, group in rows.items():
        result[a] = dict(
            **stats(group),
            **{k: sum(r["metrics"][k] for r in group) for k in keys},
            passes={
                str(i + 1): sum(r["metrics"]["passed"] for r in group if r["origin"] == i + 1)
                for i in prior
            },
        )
    result["changes"] = {k: paired(*[[r["metrics"][k] for r in rows[a]] for a in ARMS]) for k in keys}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--results", type=Path, default=ROOT / "results")
    p.add_argument("--measure", action="store_true")
    args = p.parse_args()
    folder = args.results / "repair"
    if not args.measure:
        folder.mkdir(exist_ok=True)
        prior = origins(args.results / "pilot")
        config = dict(
            original=manifest(args.results, args.model, args.binary)["original"],
            seeds=SEEDS,
            prior=digest([args.results / "pilot" / filename("quota", "empty", i) for i in prior]),
            harness=digest([Path(__file__), ROOT / "memory_lab/budget.py"]),
        )
        path = folder / "manifest.json"
        if path.exists() and read(path) != config:
            raise ValueError("Repair conditions changed")
        save(path, config)
        model = Countdown(LocalQwen(args.model, "low"))
        for j, seed in enumerate(SEEDS):
            order = [(i, a) for i in prior for a in ARMS]
            random.Random(seed).shuffle(order)
            for i, a in order:
                path = path_for(folder, i, j, a)
                if not path.exists():
                    r = trial(model, args.binary, prior[i], a, seed)
                    r["origin"] = i + 1
                    score(r, prior[i])
                    save(path, r)
                    print(path.name, r["stop"], r["seconds"], flush=True)
    result = summarize(args.results)
    save(folder / "summary.json", result)
    print(result["changes"]["passed"])


if __name__ == "__main__":
    main()
