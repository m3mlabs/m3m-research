"""End-to-end positive and negative fixtures for the handoff scoring pipeline. No model calls."""

import tempfile
from pathlib import Path
from unittest.mock import patch

from native_lab.evidence import records

from . import handoff
from .collect import sha, write
from .design import plan
from .history import SCHEMA, TARGET, archive, reasons, versions
from .intake import INTAKE, reference
from .judge import control
from .score import get
from .transfer import project_pair
from .workscore import grade_writer
from .workspace import snapshot


def synthetic(c, work):
    def attempt(path, model, cap, w, prompt, extra):
        changed = extra.get("treatment") == "carry"
        upstream = extra["stage"] == "write"
        path.mkdir(parents=True)
        trace = []
        hooks = []
        write(
            path / "request.json",
            dict(model=model, prompt=prompt, head=w.head, client=model, **extra),
        )
        if upstream:
            (w.repo / INTAKE).write_text(reference(c))
            if work:
                where = f"{SCHEMA}:4"
                if extra["start"] == "upkeep":
                    old = next(r for r in handoff.lookup(w) if r["reason"] == reasons(c, 0)[0])
                    w.m3m(
                        "update", old["id"], "--expect", old["token"], "--reason", reasons(c, 1)[0]
                    )
                else:
                    w.m3m("link", where, "--reason", reasons(c, 1)[0])
        else:
            correct = versions(c)[1]
            for k, content in control(c, correct if changed else [1 - x for x in correct]).items():
                (w.repo / k).write_text(content)
            for i, (tool, action, body) in enumerate(
                [("Read", SCHEMA, w.m3m("lookup", SCHEMA)), ("Edit", TARGET, "")]
            ):
                trace.append(
                    dict(t=5 + i * 5, kind="response", visible=[dict(type="tool_use", id=str(i))])
                )
                hooks.append(
                    dict(
                        t=6 + i * 5,
                        event="PostToolUse",
                        tool_name=tool,
                        tool_use_id=str(i),
                        input=action,
                        result="",
                        hook=body,
                    )
                )
        write(path / "session.json", dict(hooks=hooks, trace=trace))
        write(path / "source.json", snapshot(w))
        write(path / "after.json", records(w.facts()))
        write(
            path / "complete.json",
            dict(
                tokens=dict(input=1, output=2, read=3, write=4),
                seconds=1,
                hashes={p.name: sha(p) for p in path.glob("*.json")},
            ),
        )

    return attempt


def check():
    c = next(x for x in plan() if x["lapse"] and 0 in x["changed"])
    docs = archive(c)
    for start, edited in (("capture", True), ("upkeep", True), ("upkeep", False)):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            args = c, start, root, "fixture", 1, docs, False, {}
            with (
                patch.object(handoff, "guard", return_value=None),
                patch.object(handoff, "receipt", synthetic(c, edited)),
            ):
                path = handoff.record(*args)
                who, diff, test = grade_writer(c, start, path)
                assert (
                    test["pass_intake"] and who["changed"] == edited and who["identical"] != edited
                )
                handoff.consume(*args, path, ["carry", "bypass"])
                if not edited:
                    assert (path / "identical.json").exists()
                    continue
                record = next(x for x in diff if x["rewritten"])
                assert record["schema"] == [0] and record["refs"] == [0]
                for arm in ["carry", "bypass"]:
                    receipt = handoff.previous(root / c["id"] / (start + "_" + arm))
                    r, observed = project_pair(c, receipt, start, root, False)
                    assert r["ledger"]["resolved"] == (arm == "carry")
                    assert any(o["key"] == record["key"] and o["before"] for o in observed) == (
                        arm == "carry"
                    )
                    assert get(receipt / "grade.json") == r["verdict"]
    print(
        "Validated capture, update, no-write, carry, bypass and grading with isolated test doubles"
    )


if __name__ == "__main__":
    check()
