"""Extract release behavior and evidence returns. Screen token and patch data from export."""

import argparse
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .continuity import inputs, submitted, writer
from .effects import DEST, lines_of
from .history import digest
from .merge import ROLE, inventory
from .merge_sources import hash_text
from .observe import events, normalized, routes
from .score import get, lines, project, table
from .transfer import text_receipts
from .writer_signal import ticket_flags


def match_file(text, result):
    # The log filter replaces a known fixture path in both read and write events.
    content = result.replace("docs/de[redacted]", "docs/desk-transfer.txt")
    if normalized(text) in normalized(content):
        return "literal"
    lines = re.sub(r"(?m)^[ \t]*[0-9]+(?:\t|→|:)", "", content)
    if normalized(text) in normalized(lines):
        return "numbered"
    return ""


def returns(c, session, files, text, ledger):
    steps = events(session)
    edit = next((x for x in steps if x["attempt"]), None)
    boundary = edit["start"] if edit else float("inf")
    if ledger["submitted"] and not ledger["timed"]:
        boundary = None
    out = []

    def record(i, route, body, early, clipped=False):
        codes = ticket_flags(c, normalized(body))
        matches = {}
        if route in ("read", "search"):
            for file in files.values():
                if mode := match_file(file, body):
                    matches[hash_text(file)] = mode
        if matches or "1" in codes:
            out.append(
                dict(
                    step=i, route=route, before=early, tickets=codes, whole=matches, clipped=clipped
                )
            )

    record(0, "prompt", text, True)
    for i, item in enumerate(steps, 1):
        if item["failed"]:
            continue
        early = item["t"] < boundary if boundary is not None else None
        explicit, search = routes(item)
        record(
            i,
            "explicit" if explicit else "search" if search else "read",
            item["result"],
            early,
            item["truncated"],
        )
        if item["hook"]:
            record(
                i, "search_hook" if search else "read_hook", item["hook"], early, item["truncated"]
            )
    return out


def assess(parent, job, files, arm, path, claims):
    k = job["id"]
    c, _, prompt, ctl, head = inputs(k)
    request = get(path / "request.json")
    place, origin = writer(parent, job, ROLE)
    for name, value in job.items():
        if name != "arms":
            assert request[name] == value
    assert request["stage"] == "merge" and request["prompt"] == prompt
    assert request["arm"] == arm and request["model"] == "opus"
    assert job["base_head"] == head and job["prompt_hash"] == digest(prompt)
    assert all(job[name] == value for name, value in ctl.items())
    assert job["combined"] == digest([ctl["seal"], job["extra"], job["head"]])
    assert job["writer"] == origin and job["replica"] == submitted(place / "carry" / "replica")
    assert request["store"] == (job["replica"] if arm == "both" else "")
    record = project(c, path)
    ledger = record["ledger"]
    ledger.update(
        start=job["start"],
        position=job["position"],
        files=len(files),
        **{key: request[key] for key in ("writer", "store", "seal", "prompt_hash", "combined")},
    )
    active = {m["key"]: m["reason"] for m in claims["claims"] if m["action"] != "removed"}
    natural = text_receipts(path, active)
    if ledger["submitted"] and not ledger["timed"]:
        for event in natural:
            event["before"] = None
    session = get(path / "session.json")
    exposed = returns(c, session, files, prompt, ledger)
    trace = dict(
        id=k,
        arm=arm,
        natural=natural,
        evidence=exposed,
        routes=[d["deliveries"] for d in record["receipts"]],
    )
    observed = dict(id=k, arm=arm, observations=record["verdict"]["observations"])
    return ledger, record["decisions"], trace, observed


def grade(parent):
    claims = {r["id"]: r for r in lines_of("ownership-claims") if r["arm"] == ROLE}

    def one(item):
        job, files, arm, path = item
        return assess(parent, job, files, arm, path, claims[job["id"]])

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(one, inventory(parent)))
    assert values
    table(DEST / "merge-sessions.csv", [r[0] for r in values])
    table(DEST / "merge-decisions.csv", [v for r in values for v in r[1]])
    lines(DEST / "merge-delivery.jsonl", [r[2] for r in values])
    lines(DEST / "merge-observations.jsonl", [r[3] for r in values])
    print("Graded", len(values), "sessions")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    grade(p.parse_args().root.resolve())
