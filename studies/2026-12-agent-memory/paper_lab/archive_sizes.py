"""Count the text already offered in the release archive or returned by the account join."""

import argparse
import json
from pathlib import Path

from replay_lab.audit import tokenizer

from .design import ROOT
from .history import CHANNEL, archive, briefing, digest, handoffs, reasons
from .join import envelope
from .score import lines
from .workspace import materials


def describe(c, control, tok):
    mirror = archive(c)
    prompt, _, _ = briefing(c, mirror)
    assert materials(c, mirror, prompt) == control["digest"]
    approved = {p for p in mirror if p.split("/")[1] in CHANNEL.values()}
    linked = set(handoffs(c))
    recent = set(envelope(c, mirror).values())
    assert recent == set(control["ranks"]) <= linked <= approved
    amounts = {
        key: (len(value.encode()), len(tok.encode(value, add_special_tokens=False).ids))
        for key, value in mirror.items()
    }
    current_reasons = reasons(c, 1)
    amounts.update(
        {
            j: (len(s.encode()), len(tok.encode(s, add_special_tokens=False).ids))
            for j, s in enumerate(current_reasons)
        }
    )

    def measure(keys):
        return dict(
            n=len(keys),
            size=sum(amounts[k][0] for k in keys),
            tokens=sum(amounts[k][1] for k in keys),
        )

    return dict(
        id=c["id"],
        material=control["digest"],
        archive=measure(mirror),
        approvals=measure(approved),
        customer=measure(linked),
        latest=measure(recent),
        ranked=measure(control["hits"]),
        notes=measure(range(len(current_reasons))),
        notes_digest=digest(current_reasons),
    )


def run(path):
    tok = tokenizer(path)
    folder = ROOT / "paper"
    design = json.loads((folder / "schedule.json").read_text())["assignments"]
    controls = json.loads((folder / "controls.json").read_text())
    assert len(controls) == len(design) == 192
    records = []
    for c, control in zip(design, controls, strict=True):
        assert c["id"] == control["id"]
        records.append(describe(c, control, tok))
        if len(records) % 16 == 0:
            print("Measured", len(records), "mirrors", flush=True)
    lines(folder / "archive-sizes.jsonl", records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--tokenizer", required=True, type=Path)
    run(p.parse_args().tokenizer)
