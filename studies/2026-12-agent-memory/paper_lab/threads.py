"""Regenerate a graded disclosure of what triage could have contributed.

Each private packet is read in stages. Never reveal the repairs when preparing a rating.
"""

import argparse
from pathlib import Path

from replay_lab.session import present
from replay_lab.sources import RAW

from .effects import DEST, lines_of
from .local import packets
from .packets import clean, tag
from .real import population
from .score import get, lines


def inputs(folder, dest):
    data, _ = packets(folder)
    events = {}
    public = []
    for i, row in enumerate(lines_of("triage"), 1):
        k, repo = row["id"], row["project"]
        if repo not in events:
            events[repo] = get(RAW / "events" / (repo.replace("/", "__") + ".json"))
        p = data[k]
        assert (p["project"], p["opened"]) == (repo, row["opened"])
        visible = sorted(
            (e for e in events[repo][k] if e["kind"] == "issue_comment" and e["at"] < p["opened"]),
            key=lambda e: (e["at"], e["url"]),
        )
        assert [e["url"] for e in visible] == row["urls"]
        thread = clean("\n".join(present(e) for e in visible))
        assert tag(thread) == row["digest"]
        secret = dict(
            id=k,
            request=p["payload"],
            code=p["code"],
            archive=p["archive"],
            comments=[dict(at=e["at"], url=e["url"], text=clean(e["body"])) for e in visible],
        )
        lines(dest / f"{i:03d}.json", [secret])
        public.append(
            dict(
                number=i,
                id=k,
                request=tag(p["payload"]),
                code=tag(p["code"]),
                archive=tag(p["archive"]),
                thread=tag(thread),
                comments=[
                    dict(at=e["at"], url=e["url"], sha=tag(clean(e["body"]))) for e in visible
                ],
            )
        )
    assert len(public) == 114 and sum(len(q["comments"]) for q in public) == 485
    lines(DEST / "thread-inputs.jsonl", public)


def solution(dest):
    data = population()
    refs = []
    for i, row in enumerate(lines_of("triage"), 1):
        k = row["id"]
        obj = data[k]["spec"]
        assert get(dest / f"{i:03d}.json")["id"] == k
        fail = obj["FAIL_TO_PASS"]
        assert isinstance(fail, list) and len(fail)
        lines(
            dest / f"{i:03d}.accepted.json",
            [dict(id=k, selectors=fail, patch=obj["patch"], tests=obj["test_patch"])],
        )
        refs.append(
            dict(
                number=i,
                id=k,
                selectors=fail,
                patch=tag(obj["patch"]),
                tests=tag(obj["test_patch"]),
            )
        )
    lines(DEST / "thread-accepted.jsonl", refs)


def transmit(folder, dest):
    notes = []
    for i, row in enumerate(lines_of("triage"), 1):
        k = row["id"]
        v = get(folder / "triage" / (k + ".author.json"))
        assert v["id"] == k and "note" in v
        lines(dest / f"{i:03d}.handoff.json", [dict(id=k, note=v["note"])])
        notes.append(
            dict(number=i, id=k, digest=tag(v["note"]), chars=len(v["note"]), skipped=not v["note"])
        )
    lines(DEST / "thread-notes.jsonl", notes)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("stage", choices=["inputs", "solution", "transmit"])
    ap.add_argument("--packets", type=Path, required=True)
    ap.add_argument("--docs", type=Path, required=True)
    args = ap.parse_args()
    if args.stage == "inputs":
        inputs(args.packets, args.docs)
    elif args.stage == "solution":
        solution(args.docs)
    else:
        transmit(args.packets, args.docs)
