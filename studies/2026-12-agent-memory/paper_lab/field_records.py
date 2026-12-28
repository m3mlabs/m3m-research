"""Native replay submissions and returns of pre-existing historical release records."""

import argparse
import csv
from collections import Counter
from pathlib import Path

from .adjudicate import identifier
from .design import ROOT
from .effects import DEST, data, lines_of
from .handoff import previous
from .observe import events, normalized, routes
from .packets import tag
from .patch_records import controls, verification
from .real import population
from .recheck import repeat_path
from .score import get, integrity, lines, table


def crosswalk():
    with open(ROOT / "results/replay-relations.csv") as f:
        return {(r["reader"], r["earlier"]): r for r in csv.DictReader(f)}


def inputs(jobs):
    rel = crosswalk()
    records = []
    for job in jobs:
        assert sorted(job["prior"]) == sorted(note["id"] for note in job["notes"])
        for note in job["notes"]:
            k = note["id"]
            pair = rel.get((job["id"], k))
            records.append(
                dict(
                    id=job["id"],
                    prior=k,
                    project=job["project"],
                    earlier=note.get("commit"),
                    written=int("pointer" in note),
                    changed_span=int("retry" in note),
                    endpoints=note.get("active", 0),
                    drift=note.get("drift", 0),
                    trace=int(bool(pair)),
                    same_line=int(pair["lines"]) if pair else 0,
                    issue_reference=int(pair["issue_reference"]) if pair else 0,
                    discussion_reference=int(pair["before_reference"]) if pair else 0,
                    later_reference=int(pair["later_only"]) if pair else 0,
                )
            )
    assert len(records) == 614
    table(DEST / "field-priors.csv", records)
    return {(r["id"], r["prior"]) for r in records if r["trace"]}


def history(job, arm, prior, session, eligible, edited):
    index = {s["pointer"]: s for s in job["notes"] if "pointer" in s}
    rows = {tag(r["reason"]): r["reason"] for r in prior}
    assert set(rows) == (set(index) if arm == "inherited" else set())
    calls = events(session)
    edit = next(
        (e for e in calls if e["tool"] in ("Edit", "Write", "MultiEdit", "NotebookEdit")), None
    )
    mark = edit["start"] if edit else (None if edited else float("inf"))
    ret = []
    tally = Counter()
    for n, e in enumerate(calls, 1):
        manual, search = routes(e)
        tally["failed"] += int(e["failed"])
        tally["truncated"] += int(e["truncated"])
        tally["shell_or_tool_search"] += int(search)
        tally["explicit"] += int(manual)
        tally["hook_returns"] += int(bool(e["hook"]))
        tally["history_calls"] += int(
            e["tool"] == "Bash" and e["action"].startswith(("git show", "git log"))
        )
        tally["archive_named"] += int("worklog" in e["action"])
        if e["failed"]:
            continue
        pre = e["t"] < mark if mark is not None else None
        auto = normalized(e["hook"])
        result = normalized(e["result"])
        # The 11-digit id with its release prefix is useful even if the rest is clipped.
        for sig, meta in index.items():
            prior_id = meta["id"]
            rev = meta["commit"]
            for route, body in [
                ("explicit", result if manual else ""),
                ("search_hook" if search else "read_hook", auto),
            ]:
                if f"Release {rev[:11]}" in body:
                    if sig not in rows:
                        raise ValueError("Unexpected memory return")
                    ret.append(
                        dict(
                            step=n,
                            prior=prior_id,
                            route=route,
                            before=pre,
                            full=int(normalized(rows[sig]) in body),
                            trace=int((job["id"], prior_id) in eligible),
                        )
                    )
            if not manual and rev in result:
                ret.append(
                    dict(
                        step=n,
                        prior=prior_id,
                        route="archive_reference",
                        before=pre,
                        full=0,
                        trace=int((job["id"], prior_id) in eligible),
                    )
                )
    memory = [e for e in ret if e["route"] != "archive_reference"]
    early = [e for e in memory if e["before"]]
    tally.update(
        dict(
            tools=len(calls),
            timed=int(bool(edit and mark)),
            submitted=int(edited),
            before_count=len({r["prior"] for r in early}),
            distinct=len({r["prior"] for r in memory}),
            before_full=len({r["prior"] for r in early if r["full"]}),
            before_trace=len({r["prior"] for r in early if r["trace"]}),
            before_search=len({r["prior"] for r in early if r["route"] == "search_hook"}),
            before_read=len({r["prior"] for r in early if r["route"] == "read_hook"}),
            before_explicit=len({r["prior"] for r in early if r["route"] == "explicit"}),
            archive_prior=len({r["prior"] for r in ret if r["route"] == "archive_reference"}),
            denied=sum(
                len(r.get("permission_denials") or [])
                for r in session["trace"]
                if r["kind"] == "result"
            ),
        )
    )
    return dict(tally), ret


def extract(folder, real):
    tasks = lines_of("field")
    eligible = inputs(tasks)
    earlier = {(r["id"], r["arm"]): r for r in data("retained")}
    items = population()
    ledger = []
    delivery = []
    for job in tasks:
        k = job["id"]
        item = items[k]
        before, proof = controls(real, item)
        actual = []
        for arm in job["arms"] if job["count"] else ["reset"]:
            path = previous(folder / k / arm)
            receipt = integrity(path)
            req = get(path / "request.json")
            assert req["head"] == job["head"] and req["prompt"] == job["prompt"]
            assert req["id"] == k and req["treatment"] == arm
            raw = get(path / "session.json")
            prior = get(path / "prior.json")
            ans = get(path / "source.json")
            assert not ans["invalid"]
            changes = ans["changes"]
            tallies, returns = history(job, arm, prior, raw, eligible, bool(changes))
            init = next(e for e in raw["trace"] if e["kind"] == "init")
            verdict = get(path / "verdict.json")
            assert [x["status"] for x in proof] == verdict["calibration"]
            signature = identifier(changes) if changes else ""
            again = repeat_path(real, k, signature, True) if changes else None
            audit = verification(
                item, before, verdict["after"], dict(verdict, patch=signature), again
            )
            assert changes or (verdict["after"] == before and not audit["resolved"])
            test = earlier[k, arm]
            assert int(test["primary"]) == audit["resolved"]
            op = {
                s: int(test[s])
                for s in (
                    "protected",
                    "historical_failures",
                    "outside_suite",
                    "other",
                    "retained",
                    "conservative",
                )
            }
            files = set(changes)
            meta = dict(
                id=k,
                arm=arm,
                copy=0,
                sequence=job["arms"].index(arm),
                prompt=req["prompt"],
                head=req["head"],
                model=req["model"],
                client=init["claude_code_version"],
                logged=init["model"],
                input_records=len(prior),
                eligible=job["count"],
                traceable=int(any(v == k for v, _ in eligible)),
                reuse="",
                attempt=int(path.name[3:]),
                seconds=receipt["seconds"],
                session_hash=receipt["hashes"]["session.json"],
                submission_hash=receipt["hashes"]["source.json"],
                patch=signature,
                files=len(files),
                visible=int(bool(changes)),
                matched_paths=len(set(item["meta"]["paths"]) & files),
                **receipt["tokens"],
                **op,
                **tallies,
                **audit,
            )
            actual.append(meta)
            ledger.append(meta)
            delivery.append(dict(id=k, arm=arm, events=returns))
        assert len({r["model"] for r in actual}) == 1
        if not job["count"]:
            ledger.append(dict(actual[0], arm="inherited", sequence=None, reuse="reset"))
    assert len(ledger) == 118 and len(delivery) == len(earlier) == 113
    table(DEST / "field-repairs.csv", ledger)
    lines(DEST / "field-delivery.jsonl", delivery)


def check():
    rev = "72bcdde44fa" * 3 + "1234567"
    reason = f"Release {rev[:11]} addressed a different issue."
    job = dict(id="b", notes=[{"pointer": tag(reason), "commit": rev, "id": "a"}])
    prior = [dict(reason=reason)]
    for name in ["Grep", "Read", "Bash"]:
        t = dict(
            event="PostToolUse",
            tool_name=name,
            tool_use_id="a",
            t=2,
            input='{"command":"m3m status"}' if name == "Bash" else "{}",
            result=reason if name == "Bash" else rev,
            hook=reason if name != "Bash" else "",
        )
        d = dict(
            event="PostToolUse", tool_name="Write", tool_use_id="b", t=4, input="{}", result=""
        )
        trace = [dict(kind="response", t=3, visible=[dict(type="tool_use", id="b")])]
        rec, rr = history(
            job, "inherited", prior, dict(trace=trace, hooks=[t, d]), {("b", "a")}, True
        )
        assert (
            rec["distinct"] == rec["before_count"] == rec["before_full"] == rec["before_trace"] == 1
        )
        assert rec["before_search"] == (name == "Grep") and rec["before_explicit"] == (
            name == "Bash"
        )
        t["t"] = 3.5
        rec, rr = history(job, "inherited", prior, dict(trace=trace, hooks=[t, d]), set(), True)
        assert rec["distinct"] == 1 and rec["before_count"] == 0
    jobs = lines_of("field")
    links = inputs(jobs)
    print(
        "Verified public history assignments, timing and route controls",
        len(links),
        len({k for k, _ in links}),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--field", type=Path)
    parser.add_argument("--real", type=Path)
    args = parser.parse_args()
    if args.field:
        extract(args.field.resolve(), args.real.resolve())
    else:
        check()
