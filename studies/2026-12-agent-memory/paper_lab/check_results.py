"""Calibration of the analysis with known policies, without reading any participant files."""

import tempfile
from pathlib import Path
from unittest.mock import patch

from review import sensitivity

from . import effects, worlds
from . import native_results as native
from .history import FIELDS, versions
from .policies import probes
from .score import get, lines, table


def fixture(c, arm):
    old, new = versions(c)
    plan = old if arm in ("old", "upkeep_bypass") else new
    fields = FIELDS[c["domain"]]
    common = dict(id=c["id"], arm=arm)
    metadata = dict(**common, model=c["model"])
    decisions = []
    for j, v in enumerate(plan):
        decisions.append(
            dict(
                **metadata,
                order=j,
                old=old[j],
                latest=new[j],
                observed=v,
                correct=int(v == new[j]),
                tier=c["levels"][j],
                expired=int(c["levels"][j] == "handover" and c["lapse"]),
                revised=int(j in c["changed"]),
                recent="",
                prior="",
                first="",
            )
        )
    receipt = dict(
        **metadata,
        domain=c["domain"],
        head=c["id"],
        lapse=int(c["lapse"]),
        resolved=int(plan == new),
        form=1,
        correct=sum(x["correct"] for x in decisions),
        input=10,
        read=0,
        write=5,
        output=10 + int(arm == "current"),
    )
    delivered = dict(**common, routes=[[] for _ in range(6)])
    answers = [
        dict(
            wire={f.key: ans[b] for f, ans, b in zip(fields, values, plan, strict=True)},
            exact=True,
            mutation=False,
        )
        for values in probes(c)[1]
    ]
    return receipt, decisions, delivered, dict(**common, observations=answers)


def cases(panel, folder):
    pairs = []
    for c in native.FRAME.values():
        if panel == "contracts":
            for arm in c["arms"]:
                yield fixture(c, arm)
        elif panel == "joined":
            if not c["lapse"] and c["model"] == "opus":
                yield fixture(c, "current")
                yield fixture(c, "joined")
        elif c["lapse"]:
            for start in ("capture", "upkeep"):
                same = start == "capture" or c["model"] == "opus"
                pairs.append(dict(id=c["id"], start=start, identical=int(same)))
                if not same:
                    for arm in ("carry", "bypass"):
                        yield fixture(c, start + "_" + arm)
    if panel == "handoff":
        table(folder / "handoff-pairs.csv", pairs)


def check():
    with tempfile.TemporaryDirectory() as d:
        dest = Path(d)
        with patch.object(effects, "DEST", dest), patch.object(native, "DEST", dest):
            for panel in ("contracts", "joined", "handoff"):
                pre = panel + "-" if panel != "contracts" else ""
                jobs = list(cases(panel, dest))
                table(dest / (pre + "sessions.csv"), (r for r, _, _, _ in jobs))
                table(dest / (pre + "decisions.csv"), (x for _, s, _, _ in jobs for x in s))
                lines(dest / (pre + "delivery.jsonl"), (s for _, _, s, _ in jobs))
                lines(dest / (pre + "observations.jsonl"), (s for _, _, _, s in jobs))
                native.main(panel)
                with patch.object(sensitivity, "BASE", dest):
                    selected = {r["comparison"] for r in sensitivity.panel(panel)}
                    assert (
                        selected
                        == {
                            "contracts": {"A1", "A2", "B"},
                            "handoff": {"H1", "H2"},
                            "joined": {"S"},
                        }[panel]
                    )
                out = get(dest / (panel + "-results.json"))["comparisons"]
                if panel == "contracts":
                    assert out["A1"]["primary"]["mean"] == 0
                    assert out["A2"]["primary"]["upper"] > 0
                    assert out["B"]["primary"]["mean"] == 1
                    assert out["B"]["secondary"]["unchanged"]["mean"] == 0
                    assert out["B"]["secondary"]["superseded"]["mean"] == -1
                    assert out["A2"]["cost_all"]["reference"]["mean"] == 5
                    worlds.grade(dest)
                    assert all(float(row["uniform"]) == 0.5 for row in effects.data("worlds"))
                elif panel == "joined":
                    assert out["S"]["primary"]["mean"] == 0
                    assert out["S"]["primary"]["n"] == 64
                else:
                    assert out["H1"]["primary"]["mean"] == 0
                    assert out["H1"]["primary"]["identical"] == 64
                    assert out["H2"]["primary"]["mean"] == 0.5
                    assert out["H2"]["secondary"]["resolved"]["observed_comparator"] == 0
    print("Calibration of history, field, release and store contrasts passed")


if __name__ == "__main__":
    check()
