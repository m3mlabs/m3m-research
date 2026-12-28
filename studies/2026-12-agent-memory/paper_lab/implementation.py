"""Extract final proposal text after implementation. No private instructions or transcripts."""

import argparse
from pathlib import Path

from native_lab.evidence import clean

from .claims import labels, show
from .design import plan
from .effects import DEST, data, lines_of
from .history import FIELDS, SCHEMA, background, reasons, signoff
from .score import get, integrity, lines
from .workscore import card, intersects, refmark, span

NAME = "implementation"
FRAME = {c["id"]: c for c in plan()}


def address(c):
    example = card(c, dict(key="", reason="", sites=[], schema=[]))
    return dict(
        id=c["id"],
        account=example["account"],
        fields=example["fields"],
        prior=[signoff(c, j, 0)[2] for j in range(6)],
        approval=[signoff(c, j, 1)[0] for j in range(6)],
        july=reasons(c, 0),
        october=reasons(c, 1),
    )


def collect(c, reader, command, path, meta):
    done = integrity(path)
    digests = done["hashes"]
    assert digests["source.json"] == reader["submission_hash"]
    assert digests["session.json"] == reader["session_hash"]
    submitted = get(path / "source.json")
    schema = submitted[SCHEMA].splitlines()
    for j, field in enumerate(FIELDS[c["domain"]]):
        assert f'"{field.source}": "{field.key}"' in schema[j + 3]
    common = {why for locs, why in background(c)}
    original = dict(archive=[], current=meta["october"], old=meta["july"])[reader["arm"]]
    proposed = get(path / "after.json")
    texts = {p["reason"] for p in proposed}
    assert len(proposed) == int(reader["proposed"])
    assert len(texts - common - set(original)) == int(command["new"])
    assert len(set(original) - texts) == int(command["seed_lost"])
    active = []
    carried = 0
    for proposal in proposed:
        reason = proposal["reason"]
        if reason in common:
            carried += 1
            continue
        text = clean(reason)
        sites = [span(s) for s in proposal["spans"]]
        assert text == reason and all(1 <= s["start"] <= s["end"] for s in sites)
        for site in sites:
            if site["path"].endswith(".py") and site["resolved"]:
                assert site["end"] <= len(submitted[site["path"]].splitlines())
        original_index = original.index(text) if text in original else None
        active.append(
            dict(
                key=refmark((c["id"], text, sites)),
                original=original_index,
                sites=sites,
                reason=text,
                schema=[j for j in range(6) if any(intersects(site, j) for site in sites)],
            )
        )
    return dict(
        id=c["id"],
        arm=reader["arm"],
        source=digests["source.json"],
        status=digests["after.json"],
        background=carried,
        entries=active,
    )


def prepare(base):
    meta = {k: address(c) for k, c in FRAME.items()}
    commands = {(r["id"], r["arm"]): r for r in data("commands")}
    out = []
    for reader in data("sessions"):
        k, a = reader["id"], reader["arm"]
        loc = base / k / a / ("try%02d" % int(reader["attempt"]))
        out.append(collect(FRAME[k], reader, commands[k, a], loc, meta[k]))
    assert len(out) == 480
    cases = {}
    for row in sorted(out, key=lambda r: refmark(("executor", r["id"], r["arm"]))):
        k = row["id"]
        for entry in sorted(row["entries"], key=lambda m: m["key"]):
            if entry["original"] is not None:
                continue
            actual = card(FRAME[k], entry)
            assert cases.setdefault(entry["key"], actual) == actual
    lines(DEST / "implementation-context.jsonl", meta.values())
    lines(DEST / "implementation-inventory.jsonl", out)
    lines(DEST / "implementation-cards.jsonl", cases.values())
    print(
        "Histories", len(meta), "last proposal lists", len(out), "distinct new records", len(cases)
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--prepare", type=Path)
    p.add_argument("--show", type=int, nargs="+")
    a = p.parse_args()
    if a.prepare:
        prepare(a.prepare.resolve())
    else:
        cards = lines_of("implementation-cards")
        if a.show:
            for n in a.show:
                assert 1 <= n <= len(cards)
                show(n, cards[n - 1])
        else:
            current = labels(NAME, cards, False)
            remaining = [i for i, r in enumerate(cards, 1) if r["key"] not in current]
            print(len(current), "of", len(cards), "next", remaining[:6])
