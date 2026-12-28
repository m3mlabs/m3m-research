"""Measure which existing reasons a fresh reader could get on the later snapshot."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from .archive import build
from .measure import normalize
from .replay import Frozen, range_for
from .run import digest, save
from .workspace import ROOT


def locate(item, archive):
    """Exact whole passage, with no use of m3m's own resolution or future labels."""
    path, start, end = range_for(item["spans"][0], archive.before)
    original = archive.before[path].splitlines()[start - 1 : end]
    current = archive.later.get(path, "").splitlines()
    choices = [
        i + 1
        for i, s in enumerate(current)
        if s == original[0] and current[i : i + len(original)] == original
    ]
    return path, start, choices[0] if len(choices) == 1 else None


def probe(ws, archive):
    records = archive.background
    by_file = defaultdict(list)
    targets = {normalize(item["reason"]) for item in records}
    assert len(targets) == len(records)
    assert targets == {normalize(item["reason"]) for item in ws.entries()}
    for i, item in enumerate(records, 1):
        path, start, actual = locate(item, archive)
        by_file[path].append((i, start, actual, normalize(item["reason"])))
    measured = []
    for j, (path, items) in enumerate(by_file.items(), 1):
        if path not in ws.files:
            raise ValueError("File missing. Revisit the probe for renames or deletions.")
        ws.begin(f"browse-{j}")
        _, partial = ws.tool("read", dict(path=path))
        result, _ = ws.tool("m3m", dict(command="lookup " + path))
        raw = ws.m3m("lookup", path, check=True)[1]
        all_rows = ws.m3m("lookup", path, "--max-rows", "all", check=True)[1]
        for i, old, current, reason in items:
            row = dict(
                position=i,
                density=len(items),
                location="unmatched" if current is None else "same" if current == old else "moved",
                first_slice=reason in normalize(partial),
                file_lookup=reason in normalize(result),
                raw_file_lookup=reason in normalize(raw),
                all_file_lookup=reason in normalize(all_rows),
                all_file_chars=len(all_rows),
                clipped="Output limited to 3600 characters" in result,
            )
            measured.append(row)
            if current is None:
                continue
            point = f"{path}:{current}"
            # As a follow-up to the broad read, without a new session. Each
            # target gets its own history, including suppression state.
            ws.begin(f"narrow-{i}")
            _, broad = ws.tool("read", dict(path=path))
            _, narrow = ws.tool("read", dict(path=point))
            assert (reason in normalize(broad)) == row["first_slice"]
            ws.begin(f"direct-{i}")
            _, direct = ws.tool("read", dict(path=point))
            _, repeat = ws.tool("read", dict(path=point))
            lookup, _ = ws.tool("m3m", dict(command="lookup " + point))
            row.update(
                exact=reason in normalize(direct),
                repeat=reason in normalize(repeat),
                narrow=reason in normalize(narrow),
                either_read=reason in normalize(broad + "\n" + narrow),
                precise_lookup=reason in normalize(lookup),
                hook_chars=len(direct),
                other_reasons=sum(r != reason and r in normalize(direct) for r in targets),
            )
            if old != current and old <= len(ws.files[path].splitlines()):
                ws.begin(f"original-{i}")
                _, before = ws.tool("read", dict(path=f"{path}:{old}"))
                row["original_line"] = reason in normalize(before)
        if j % 10 == 0:
            print("Checked files", j, flush=True)
    return sorted(measured, key=lambda r: r["position"])


def summarize(rows):
    def group(values):
        direct = [r for r in values if "exact" in r]
        where = [r for r in values if "original_line" in r]
        return dict(
            n=len(values),
            located=len(direct),
            file_clip_rows=sum(r["clipped"] for r in values),
            locations=dict(Counter(r["location"] for r in values)),
            **{
                k: sum(r[k] for r in values)
                for k in ("first_slice", "file_lookup", "raw_file_lookup", "all_file_lookup")
            },
            **{
                k: sum(r[k] for r in direct)
                for k in ("exact", "repeat", "narrow", "either_read", "precise_lookup")
            },
            exact_with_extra=sum(r["other_reasons"] > 0 for r in direct),
            moved_original_available=len(where),
            moved_original_recalled=sum(r["original_line"] for r in where),
        )

    return dict(
        all=group(rows),
        by_density={
            str(n): group([r for r in rows if r["density"] == n])
            for n in sorted({r["density"] for r in rows})
        },
        by_location={
            k: group([r for r in rows if r["location"] == k]) for k in ("same", "moved", "unmatched")
        },
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--out", type=Path, default=ROOT / "results/reach.json")
    args = p.parse_args()
    archive = build(args.repo)
    with closing(Frozen(archive, args.binary)) as ws:
        ws.advance(archive.later, "later")
        rows = probe(ws, archive)
    summary = summarize(rows)
    save(
        args.out,
        dict(binary=digest([args.binary]), archive=archive.summary(), summary=summary, rows=rows),
    )
    print(json.dumps(summary["all"], indent=2))


if __name__ == "__main__":
    main()
