"""Check delivery with and without the m3m display prefix on continuation lines."""

import argparse
import json
from pathlib import Path

from .collect import write
from .effects import DEST, data, lines_of
from .handoff import adopt, previous
from .history import SCHEMA, TARGET, archive, digest
from .observe import events, normalized, routes
from .ownership import FRAME
from .routes import hook
from .score import get, integrity, lines
from .ticket_run import ungutter
from .workspace import setup


def match(text, active):
    plain, trim = normalized(text), normalized(ungutter(text))
    raw = []
    added = []
    for key, reason in active.items():
        term = normalized(reason)
        assert term
        if term in plain:
            raw.append(key)
        elif term in trim:
            added.append(key)
    return sorted(raw), sorted(added)


def simulated(w, k, a, claims, original):
    result = {}
    for label, name in [("schema", SCHEMA), ("exporter", TARGET)]:
        details = {}
        receipt = hook(
            w.repo,
            w.env,
            k + "k" + a + label,
            "cat " + name,
            (w.repo / name).read_text(),
            detail=details,
        )
        assert not any(receipt["rc"])
        text = details["read"]
        raw, added = match(text, claims)
        seen = json.loads(w.m3m("lookup", name, "--json"))
        exact = [r["reason"] for q in seen["sites"] for r in q["raises"]]
        row = dict(
            hook=raw,
            hook_hash=digest(text),
            lookup_hash=digest(sorted(exact)),
            lookup=sorted(
                key
                for key, msg in claims.items()
                if any(normalized(t) == normalized(msg) for t in exact)
            ),
        )
        assert row == original[label]
        result[label] = dict(**row, added=added)
    return result


def writers(parent, inputs):
    folder = parent / "display"
    folder.mkdir(exist_ok=True)
    audit = []
    for i, r in enumerate(lines_of("ownership-probes"), 1):
        k, a = r["id"], r["arm"]
        old = previous(parent / "ownership" / k / a)
        assert old
        path = folder / (k + "." + a + ".json")
        if not path.is_file():
            c = FRAME[k]
            with setup(c, "archive", archive(c)) as w:
                adopt(w, old / "carry")
                check = simulated(w, k, a, inputs[k, a], r["probes"])
                write(path, dict(id=k, arm=a, probes=check))
        audit.append(get(path))
        if i % 10 == 0:
            print("Display checks", i, flush=True)
    lines(DEST / "ownership-display.jsonl", audit)


def readers(parent, inputs):
    observed = {(r["id"], r["arm"]): r for r in lines_of("continuity-delivery")}
    audit = []
    for q in data("continuity-sessions"):
        k, a = q["id"], q["arm"]
        path = previous(parent / "continuity" / k / a)
        assert integrity(path)["hashes"]["session.json"] == q["session_hash"]
        steps = events(get(path / "session.json"))
        edit = next((e for e in steps if e["attempt"]), None)
        mark = edit["start"] if edit else float("inf")
        if int(q["submitted"]) and not int(q["timed"]):
            mark = None
        raw, extra = [], []
        for i, e in enumerate(steps, 1):
            if e["failed"]:
                continue
            manual, search = routes(e)
            for route, text in (
                ("explicit", e["result"] if manual else ""),
                ("search_hook" if search else "read_hook", e["hook"]),
            ):
                if not text:
                    continue
                original, added = match(text, inputs[k, a])
                for keys, target in [(original, raw), (added, extra)]:
                    for key in keys:
                        target.append(
                            dict(
                                key=key,
                                step=i,
                                route=route,
                                before=e["t"] < mark if mark is not None else None,
                            )
                        )
        assert sorted(map(digest, raw)) == sorted(map(digest, observed[k, a]["natural"]))
        audit.append(dict(id=k, arm=a, original=digest(observed[k, a]["natural"]), added=extra))
    lines(DEST / "continuity-display.jsonl", audit)


def test():
    text = (
        "m3m: 1 mem in file.txt\n12 (proposed)\n  use A for this field\n  | 1 = B\n  |   | customer"
    )
    assert match(text, {"a": "use A for this field\n1 = B\n  | customer", "b": "1 = B"}) == (
        ["b"],
        ["a"],
    )
    assert match(text, {"a": "use A for this field\n1 = B\ncustomer"}) == ([], [])
    assert match(text, {"z": "use A for this field\n2 = B"}) == ([], [])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["writers", "readers", "check"])
    p.add_argument("--root", type=Path)
    args = p.parse_args()
    test()
    if args.phase != "check":
        active = {
            (q["id"], q["arm"]): {
                m["key"]: m["reason"] for m in q["claims"] if m["action"] != "removed"
            }
            for q in lines_of("ownership-claims")
        }
        (writers if args.phase == "writers" else readers)(args.root.resolve(), active)
