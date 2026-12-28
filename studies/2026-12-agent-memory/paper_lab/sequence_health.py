"""Post hoc check of self-reference with the upstream regression's exemptions."""

import argparse
import tempfile
from pathlib import Path

from replay_lab.validate import safety

from .effects import DEST, data
from .packets import tag
from .real import envs
from .score import lines
from .sequence import advance, checkout, verify
from .sequence_exceptions import exception
from .survival import check_env

SETTINGS = "suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]"
FILE = "hypothesis-python/tests/nocover/test_recursive.py"


def main(parent):
    items, cases, series, programs = verify()
    check_env(parent)
    (t,) = [r for r in cases if r.get("number") == 69]
    mirror = items[t["id"]]["mirror"]
    source = programs[69]
    changed = source.replace(
        "from hypothesis import settings", "from hypothesis import HealthCheck, settings"
    ).replace("deadline=None)", "deadline=None, " + SETTINGS + ")")
    assert source.count("deadline=None)") == changed.count(SETTINGS) == 1
    start, stop = [
        r
        for r in data("sequence-events")
        if r["code"] == "69" and r["event"] in ("departure", "recovery")
    ]
    states = [r for r in series if 69 in r["active"]]
    where = {r["head"]: i for i, r in enumerate(states)}
    group = states[where[start["parent"]] : where[stop["head"]] + 1]
    assert len(group) == 81 and states[0]["head"] == t["landing"]
    opening = dict(head=t["base"], tree=safety(mirror, t["base"]), environment=t["environment"])
    environments = envs(parent)
    entries = []
    for batch in [[opening], [states[0]], group]:
        with tempfile.TemporaryDirectory(prefix="health-") as place:
            dest, g = checkout(Path(place).resolve(), mirror, batch[0])
            for i, state in enumerate(batch):
                if i:
                    advance(g, state)
                venv = environments[tuple(state["environment"])]
                rev = state["head"]
                test = dest / FILE
                upstream = test.read_text() if test.is_file() else ""
                fields = dict(
                    revision=rev,
                    environment=state["environment"],
                    test=tag(upstream),
                    present="def test_self_ref_regression(" in upstream,
                    same_setting=SETTINGS
                    in upstream.split("def test_self_ref_regression(")[0][-240:],
                )
                for key, script in [("original", source), ("exempt", changed)]:
                    fields[key] = [
                        exception(venv, dest, script, "hypothesis", True) for _ in range(2)
                    ]
                assert not g("status", "--porcelain")
                entries.append(fields)
                print(
                    rev[:10],
                    fields["same_setting"],
                    fields["original"][0]["detail"],
                    fields["exempt"][0]["status"],
                    flush=True,
                )
    lines(DEST / "sequence-health.jsonl", entries)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    main(p.parse_args().root.resolve())
