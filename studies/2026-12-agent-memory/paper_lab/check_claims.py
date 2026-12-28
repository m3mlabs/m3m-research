"""Calibration for statement adjudication, stale co-existence, and final response coding."""

import json
import tempfile
from pathlib import Path
from unittest.mock import patch

from review import flow

from . import answers, claims, effects
from .check_results import fixture
from .collect import sha, write
from .history import SCHEMA, reasons
from .score import get, lines, table
from .workscore import card, classify


def entry(c, j, v):
    loc = dict(path=SCHEMA, start=j + 4, end=j + 4, resolution="resolved")
    return dict(reason=reasons(c, v)[j], revision=str(v), tier="proposed", sides=[loc])


def build(p):
    notes, cards, masks = [], {}, {}
    sessions, outcomes, seen = [], [], []
    for i, c in enumerate(claims.FRAME.values()):
        for start in ("upkeep", "capture"):
            old = start == "upkeep"
            before = {str(j): entry(c, j, 0) for j in range(6)} if old else {}
            after = before.copy()
            if i % 4 < 2:
                if i % 4 or not old:
                    after = {}
                after.update({f"new{j}": entry(c, j, 1) for j in range(6)})
            diff = classify(c, before, after)
            for m in diff:
                if m["seed"] is not None:
                    continue
                cards[m["key"]] = card(c, m)
                assert len(m["schema"]) == 1
                j = m["schema"][0]
                masks[m["key"]] = "." * j + "C" + "." * (5 - j)
            key = dict(id=c["id"], start=start, model="opus")
            n = int(before != after)
            notes.append(dict(**key, claims=diff))
            sessions.append(
                dict(
                    **key,
                    input=100,
                    output=100 + n,
                    write=80,
                    read=100,
                    pass_intake=1,
                    original_exporter=1,
                    original_tests=1,
                    tests_added=1,
                    implemented=1,
                    writes=6 * n,
                    revised_text=6 * n,
                    changed=n,
                    identical=1 - n,
                    edited=0,
                    added=6 * n,
                    removed=max(0, len(before) + 6 * n - len(after)),
                )
            )
            if n:
                for arm in ("carry", "bypass"):
                    name = start + "_" + arm
                    _, fields, deliver, _ = fixture(c, name)
                    outcomes.extend(fields)
                    natural = [
                        dict(key=m["key"], route="read_hook", before=True)
                        for m in diff
                        if m["action"] != "removed" and arm == "carry"
                    ]
                    seen.append(dict(**deliver, natural=natural))
    lines(p / "handoff-claims.jsonl", notes)
    lines(p / "handoff-cards.jsonl", (cards[k] for k in sorted(cards)))
    table(p / "handoff-writers.csv", sessions)
    table(p / "handoff-decisions.csv", outcomes)
    lines(p / "handoff-delivery.jsonl", seen)
    (p / "claims").mkdir()
    (p / "claims/handoff-1.tsv").write_text(
        "".join(
            f"{i}\t{masks[key]}\tSame text as current signoff.\n"
            for i, key in enumerate(sorted(cards), 1)
        )
    )
    claims.group("handoff")
    claims.received()
    summary = get(p / "handoff-quality.json")
    a = summary["upkeep"]
    assert a["fields"]["all"]["conflict"] == 16 * 3
    assert a["writers"]["old_with_intake"]["positive"] == 48
    assert a["writers"]["all_fields"]["positive"] == 16
    assert summary["capture"]["writers"]["both_expired"]["positive"] == 32
    d = effects.data("handoff-seen")
    assert len(d) == 384 and all(r["new_seen"] == "1" for r in d)
    table(
        p / "handoff-pairs.csv",
        (
            dict(
                id=s["id"],
                start=s["start"],
                identical=s["identical"],
                attempts=2 * (1 - s["identical"]),
            )
            for s in sessions
        ),
    )
    table(p / "handoff-sessions.csv", (dict(id=s["id"], arm=s["arm"], model="opus") for s in seen))
    table(
        p / "handoff-effects.csv",
        (
            dict(
                id=s["id"],
                question="H2" if s["start"] == "upkeep" else "H1",
                identical=s["identical"],
                delta=int(s["start"] == "upkeep" and not s["identical"]),
            )
            for s in sessions
        ),
    )
    table(
        p / "sessions.csv",
        (dict(id=c["id"], arm="current", model=c["model"]) for c in claims.FRAME.values()),
    )
    table(
        p / "contracts-effects.csv",
        (
            dict(id=c["id"], question=q, delta=1)
            for c in claims.FRAME.values()
            for q in (["A2", "B"] if "old" in c["arms"] else ["A2"])
        ),
    )
    with patch.object(flow, "P", p):
        capture, upkeep = (flow.stage(*item) for item in flow.LINKED)
        assert capture["possible"] == upkeep["possible"] == 0.5
        assert capture["sequence"]["correct"]["fields"] == 64
        assert capture["matched"]["n"] == 32 and upkeep["matched"]["n"] == 16
        assert upkeep["observed_effect"] == 0.5 and upkeep["scenario_all"] == 0.25
        assert upkeep["exits"]["no_unopposed_rule"]["helped"] == 48
        assert upkeep["claims"]["bypass_old_behavior"] == 96
        assert flow.paths(0, 1, 0, 1, 0) == "not_observed"
        assert flow.paths(0, 1, 1, 0, 1) == "seen_wrong"


def verify_answers(p):
    assert (
        answers.display("See /private/tmp/arb/r1/delivery/outbound.py")
        == "See delivery/outbound.py"
    )
    for model in ["opus", "astra"]:
        result = answers.final(
            dict(
                trace=[
                    dict(kind="result", result="end"),
                    dict(kind="agent_message", text="old"),
                    dict(kind="agent_message", text="end"),
                ]
            ),
            model,
        )
        assert result == "end"
    work = p / "reviews"
    c = next(c for c in claims.FRAME.values() if "old" in c["arms"])
    jobs, entries, decisions = [], [], []
    for arm in c["arms"]:
        base = p / c["id"] / arm / "try00"
        base.mkdir(parents=True)
        jobs.append((c["id"], base))
        model = c["model"]
        tags = [dict(kind="agent_message", text=arm), dict(kind="result", result=arm)]
        write(base / "session.json", dict(trace=tags))
        write(base / "request.json", dict(id=c["id"], model=model))
        digest = sha(base / "session.json")
        write(base / "complete.json", dict(hashes={"session.json": digest}))
        session, fields, _, _ = fixture(c, arm)
        entries.append(dict(**session, session_hash=digest, submitted=1))
        decisions.extend(fields)
    with patch.object(answers, "PAPER", p), patch.object(answers, "ordered", return_value=jobs):
        answers.prepare("contracts", p, work)
        refs = list(map(json.loads, (work / "index.jsonl").read_text().splitlines()))
        table(p / "sessions.csv", entries)
        table(p / "decisions.csv", decisions)
        labels = {r["index"]: ("N", "") for r in refs}
        result = answers.summarize(answers.combine("contracts", work, refs, labels))["all"]
        assert result["silent"] == result["wrong_expired"] == result["obsolete"] == 1


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        with patch.object(claims, "DEST", root), patch.object(effects, "DEST", root):
            build(root)
        verify_answers(root / "disclosures")
    print("Claim and clarification tests passed")
