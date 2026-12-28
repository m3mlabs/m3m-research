"""Build an evaluator-only index, provenance ledger and self-contained reading room."""

import argparse
import json
from pathlib import Path

from field_lab.history import digest

from .catalog import encode
from .dataset import assemble, sheet
from .sources import HERE, RAW, checksum

TABLES = (
    "catalog chains timeline trajectory-receipts leads archive-audit rankings query-hits "
    "opening opening-leads opening-rankings opening-query-hits recheck repeat validation exports stream"
).split()
REPORTS = "inventory search opening-search stream handoff company".split()
FOLDERS = "discussions events landings controls recovery fresh".split()


def manifest(raw):
    originals = {name: checksum(HERE / name) for name in ("sources.json", "mirrors.json")}
    derived = {
        name + ext: checksum(raw / (name + ext))
        for stage, ext in ((TABLES, ".jsonl"), (REPORTS, ".json"))
        for name in stage
    }
    for stage in FOLDERS:
        group = {
            str(f.relative_to(raw)): checksum(f)
            for f in sorted((raw / stage).rglob("*.json*"))
            if f.is_file()
        }
        if not group:
            raise ValueError("Missing evidence " + stage)
        derived[stage] = dict(files=len(group), sha256=digest(encode(group).encode()))
    return dict(inputs=originals, receipts=derived)


def embedded(data):
    return encode(data).replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")


def report(summary, rows, pairs):
    fields = (
        "id project language partition screen_rank in_queue eligible_writers issue pr opened integrated "
        "opening_status opening_base tree partial reviewable worklog prior_requests tokens same_file line_changes "
        "chains cross_file prompt_refs bm25 recent opening_control repeat_control twice published_control diagnostic"
    ).split()
    packed = [fields] + [[r[k] for k in fields] for r in rows]
    data = embedded(dict(summary=summary, records=packed, relationships=pairs))
    template = (HERE.parent / "templates/replay.html").read_text()
    if template.count("__REPLAY_DATA__") != 1:
        raise ValueError("Missing page data slot")
    return template.replace("__REPLAY_DATA__", data)


def build(raw, out, verify):
    summary, rows, pairs, events = assemble(raw)
    files = {
        "replay.csv": sheet(rows),
        "replay-relations.csv": sheet(pairs),
        "replay-stream.jsonl": "".join(encode(e) + "\n" for e in events),
        "replay.json": json.dumps(summary, indent=2, sort_keys=True) + "\n",
        "replay.html": report(summary, rows, pairs),
    }
    ledger = manifest(raw)
    ledger["outputs"] = {n: digest(data.encode()) for n, data in files.items()}
    files["replay-checksums.json"] = json.dumps(ledger, indent=2, sort_keys=True) + "\n"
    if verify:
        changed = [
            name
            for name, text in files.items()
            if not (out / name).is_file() or (out / name).read_bytes() != text.encode()
        ]
        if changed:
            raise ValueError("Different dataset or release files: " + ", ".join(changed))
    else:
        out.mkdir(exist_ok=True, parents=True)
        for name, data in files.items():
            (out / name).write_text(data)
    print(
        "Verified" if verify else "Wrote",
        len(files),
        "files,",
        len(rows),
        "tasks,",
        len(pairs),
        "relations,",
        len(events),
        "scheduled events,",
        summary["controls"]["twice"],
        "repeated exact controls.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--out", type=Path, default=HERE.parent / "results")
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    build(args.raw, args.out, args.verify)
