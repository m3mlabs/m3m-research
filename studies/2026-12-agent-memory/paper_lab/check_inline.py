"""Calibration of the comment and maintained-record contrast with known old and new policies."""

import tempfile
from pathlib import Path
from unittest.mock import patch

from . import effects, inline_results
from .check_results import fixture
from .history import reasons
from .inline import order
from .score import get, lines, table


def check_receipt(c):
    def row(time, body="", hook="", edit=False):
        return dict(
            result=body,
            hook=hook,
            attempt=edit,
            start=time - 1,
            t=time,
            action="git grep F",
            tool="Bash",
            failed=False,
        )

    now = reasons(c, 1)[3]
    before = reasons(c, 0)[1]
    rows = [row(5, before), row(9, hook=now), row(10, edit=True), row(11, now)]
    events = inline_results.monitor(c, {"submitted": 1}, rows)
    assert [e["before"] for e in events] == [True, False, False]
    assert [e["route"] for e in events] == ["search", "search_hook", "search"]
    assert [e["version"] for e in events] == [0, 1, 1]
    assert all(r["before"] is None for r in inline_results.monitor(c, {"submitted": 1}, rows[:2]))
    assert all(r["before"] for r in inline_results.monitor(c, {"submitted": 0}, rows[:2]))


def check():
    with tempfile.TemporaryDirectory() as d:
        dest = Path(d)
        with patch.object(effects, "DEST", dest), patch.object(inline_results, "PAPER", dest):
            jobs = []
            seals = []
            for c, pair in order():
                check_receipt(c)
                sig = {a: c["id"] + "-" + a for a in pair}
                seals.append(dict(id=c["id"], heads=sig))
                for a in pair:
                    sample = fixture(dict(c, model="opus"), "current" if a == "linked" else "old")
                    session, fields, seen, obs = sample
                    session["head"] = sig[a]
                    seen["exact"] = []
                    for row in [session, seen, obs, *fields]:
                        row["arm"] = a
                    jobs.append(sample)
            table(dest / "inline-sessions.csv", (r for r, _, _, _ in jobs))
            table(dest / "inline-decisions.csv", (x for _, s, _, _ in jobs for x in s))
            lines(dest / "inline-delivery.jsonl", (s for _, _, s, _ in jobs))
            lines(dest / "inline-observations.jsonl", (s for _, _, _, s in jobs))
            lines(dest / "same-seals.jsonl", seals)
            inline_results.summarize()
            out = get(dest / "inline-results.json")
            assert out["scores"]["expired"]["mean"] == 0.5
            assert out["scores"]["resolved"]["mean"] == 1
            assert out["scores"]["retained"]["mean"] == 0.5
            assert out["cost_all"]["reference"]["mean"] == 5
    print("C calibration passed")


if __name__ == "__main__":
    check()
