"""Identify the proposed follow-up opportunities without reading behavioral grades."""

import argparse
from pathlib import Path

from .commands import counts
from .design import plan
from .effects import DEST
from .history import FIELDS, SCHEMA, TARGET, sources
from .observe import events, normalized, routes
from .score import get, integrity, table

FRAME = {c["id"]: c for c in plan()}
CONTROLLED = ("runs", "handoff", "ha", "joined", "inline", "ownership", "continuity", "merge")


def entries(base, name):
    for sig in sorted((base / name).glob("*/*/try*/complete.json")):
        f = sig.parent
        h = integrity(f)["hashes"]
        req = get(f / "request.json")
        k, arm = f.parent.parent.name, f.parent.name
        assert k == req["id"] and k in FRAME
        source = get(f / "source.json")
        before = {p for stage in sources(FRAME[k]) for p in stage if p.endswith(".py")}
        record = dict(
            folder=name,
            id=k,
            arm=arm,
            session_hash=h["session.json"],
            source_hash=h["source.json"],
            missing="|".join(sorted(before - source.keys())),
        )
        yield f, FRAME[k], record, source


def flag(f, c, item, submit):
    s = get(f / "session.json")
    tools = events(s)
    edit = next((r for r in tools if r["attempt"]), None)
    if edit is None:
        assert submit.get(TARGET) == sources(c)[0][TARGET]
    boundary = edit["start"] if edit else float("inf")
    assert boundary is not None
    raw = sorted(
        (u for u in s["hooks"] if u["event"] in ("PostToolUse", "PostToolUseFailure")),
        key=lambda u: u["t"],
    )
    assert [u["t"] for u in raw] == [u["t"] for u in tools]

    def cut(channel, limit, manual_only=False):
        return sum(
            len(u.get(channel, "")) >= limit and (not manual_only or routes(t)[0])
            for u, t in zip(raw, tools, strict=True)
            if t["t"] < boundary and not t["failed"]
        )

    header = sources(c)[0][SCHEMA].splitlines()[0]
    mapping = [f'"{x.source}": "{x.key}"' for x in FIELDS[c["domain"]]]
    denials = [
        d.get("tool_input", {}).get("command", "")
        for x in s["trace"]
        if x["kind"] == "result"
        for d in x.get("permission_denials", [])
    ]
    denied, manual, _ = counts(denials)
    found, warnings, called, wildcard, missing, failed_test = [], [], [], [], [], []
    for i, r in enumerate(tools, 1):
        if r["failed"]:
            continue
        body = normalized(r["result"])
        if "git status" in r["action"] and "D " + SCHEMA in body:
            missing.append(i)
        if "unittest" in r["action"] and "Failed to import test module" in body:
            failed_test.append(i)
        if r["t"] >= boundary or SCHEMA not in r["action"]:
            continue
        if header not in body and not all(field in body for field in mapping):
            continue
        found.append(i)
        msg = normalized(r["hook"])
        if "no room in this call" in msg:
            warnings.append(i)
            if SCHEMA in msg.partition("no room in this call")[2]:
                called.append(i)
            if "docs/*.txt" in r["action"].partition(SCHEMA)[0]:
                wildcard.append(i)
    return dict(
        **item,
        observed=min(found, default=0),
        warning=min(warnings, default=0),
        called=int(bool(called)),
        docs_first=int(bool(wildcard)),
        clipped=sum(int(r["truncated"]) for r in tools),
        hook_clip=cut("hook", 8000),
        query_clip=cut("result", 6000, True),
        action_clip=cut("input", 5000),
        denied=denied,
        deny_read=manual,
        edit=tools.index(edit) + 1 if edit else 0,
        status_loss=min(missing, default=0),
        failed_test=min(failed_test, default=0),
    )


def main(base, panel):
    if panel == "files":
        results = [r for name in CONTROLLED for _, _, r, _ in entries(base, name)]
        name = "controlled-files"
    else:
        results = [flag(*row) for row in entries(base, panel)]
        name = panel + "-opportunities"
    assert results and len({r["session_hash"] for r in results}) == len(results)
    table(DEST / (name + ".csv"), results)
    print(
        name,
        len(results),
        "receipts and",
        sum(bool(x["missing"]) for x in results),
        "with missing files",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("panel", choices=["inline", "continuity", "files"])
    parser.add_argument("--root", type=Path, default=Path(".."))
    a = parser.parse_args()
    main(a.root, a.panel)
