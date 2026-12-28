"""Prepare grade-free ordinary-return cards from M. Keep the actual text private."""

import argparse
import json
from pathlib import Path

from native_lab.evidence import hook_event
from review.available import digest, gaps, ratings_by_id

from .effects import DEST, data, lines_of
from .handoff import previous
from .observe import routes
from .packets import tag
from .score import get, integrity, lines, stable
from .ticket_evidence import match_range, materials, observations
from .ticket_prepare import mask
from .ticket_run import ordered, separate


def evidence(raw, reads, packet, record):
    """Display the metered file range where known. Never display the model trace."""
    rows = [
        x
        for x in sorted(raw["hooks"], key=lambda h: h["t"])
        if x["event"] in ("PostToolUse", "PostToolUseFailure", "SessionStart")
    ]
    assert len(rows) == len(record["returns"])
    ranges = {r["id"]: r for r in reads}
    for event, h in zip(record["returns"], rows, strict=True):
        if (
            event.get("failed")
            or not event["before"]
            or event["tool"] not in ("Read", "Grep", "Glob", "Bash")
        ):
            continue
        item = hook_event(h)
        assert item["tool"] == event["tool"]
        if routes(item)[0]:
            continue
        content = item["result"]
        clipped = bool(item["truncated"])
        if event.get("verified"):
            rr = ranges[h["tool_use_id"]]
            assert rr["digest"] == event["range_sha"]
            doc = "discussion" if rr["file"] == "discussion.txt" else "request"
            content = match_range(rr, packet[doc])
            assert content is not None
            clipped = False
        # Review only the content. A permission or command string can reveal the treatment.
        assert isinstance(content, str)
        info = dict(
            step=event["step"],
            tool=item["tool"],
            clipped=clipped,
            chars=len(content),
            hash=tag(content),
        )
        yield info, mask(content)


def cards(parent, partial=False):
    cases = ratings_by_id()
    enrolled = ordered()
    physical = observations(parent)
    if not partial:
        assert [(x["id"], x["arm"]) for x in physical] == [
            (t["id"], a) for t in enrolled for a in separate(t)
        ]
    export(parent, enrolled, cases, gaps(physical, cases))


def export(parent, enrolled, cases, todo, stem="ordinary", runs="tickets"):
    jobs = {x["id"]: x for x in enrolled}
    comments = {r["id"]: r for r in lines_of("triage")}
    disposition = {r["id"]: r for r in data("thread-judgments")}
    directory = parent / (stem + "-cards")
    directory.mkdir(exist_ok=True)
    public = []
    for i, record in enumerate(todo, 1):
        k = record["id"]
        place = previous(parent / runs / k / record["arm"])
        assert place and integrity(place)["hashes"]["session.json"] == record["session"]
        raw = get(place / "session.json")
        reads = get(place / "reads.json")["reads"]
        packet = materials(parent, jobs[k], comments[k], disposition[k])
        pairs = list(evidence(raw, reads, packet, record))
        n = int(cases[k]["number"])
        # An opaque content-independent permutation and no arm, grade or model output.
        key = digest(record["session"])
        inventory = dict(card=i, number=n, key=key, events=[header for header, text in pairs])
        public.append(inventory)
        card = dict(number=n, events=[dict(**header, text=text) for header, text in pairs])
        stable(directory / (key + ".json"), json.dumps(card, sort_keys=True) + "\n")
    lines(DEST / (stem + "-inventory.jsonl"), public)
    print(len(public), "cards", sum(e["chars"] for s in public for e in s["events"]), "characters")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument(
        "--partial", action="store_true", help="Only when the run was stopped by a resource limit"
    )
    a = parser.parse_args()
    cards(a.root.resolve(), a.partial)
