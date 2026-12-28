"""Recover an actual landing of both diffs on the first-parent history. Never execute a patch."""

import argparse
import json
import re
import subprocess
import tempfile
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import ENV, digest, git

from .catalog import catalog, parquet_rows
from .sources import RAW, SHA, datasets, repositories

RAW_OPTS = ("--raw", "--no-abbrev", "--no-renames", "-z", "--no-ext-diff", "--no-textconv")
HEADER = re.compile(rb"([a-f0-9]{40})\t(\d+)")


def entries(output):
    parts = iter(output.split(b"\0"))
    for part in parts:
        if not part:
            continue
        if match := HEADER.fullmatch(part):
            yield match[1].decode(), int(match[2])
            continue
        raw = part.lstrip(b"\n")
        if not raw.startswith(b":") or len(raw.split()) != 5:
            raise ValueError("Bad raw diff")
        yield next(parts).decode("utf-8", "surrogateescape"), raw


def history(repo, tip):
    """Read the mainline in topology order. Match path, modes and full old AND new blob IDs."""
    raw = git(
        repo,
        "log",
        "--first-parent",
        "--reverse",
        "--diff-merges=first-parent",
        "--format=%H%x09%ct",
        *RAW_OPTS,
        tip,
    )
    order = {}
    changes = defaultdict(list)
    dates = []
    revisions = []
    totals = Counter()
    for key, value in entries(raw):
        if isinstance(value, int):
            order[key] = len(revisions)
            dates.append(value)
            revisions.append(key)
        else:
            pos = len(revisions) - 1
            changes[key, value].append(pos)
            totals[pos] += 1
    if not revisions or revisions[-1] != tip or len(order) != len(revisions):
        raise ValueError("Invalid first parent chain")
    return order, dates, revisions, changes, totals


class Excluded(Exception):
    pass


def reconstruct(repo, base, test_patch, patch):
    """Use disposable index and objects. Never create a worktree or run setup, hooks or tests."""
    if not SHA.fullmatch(base):
        raise ValueError("Bad base")
    with tempfile.TemporaryDirectory() as folder:
        scratch = Path(folder)
        objects = scratch / "objects"
        objects.mkdir()
        env = {
            **ENV,
            "GIT_INDEX_FILE": str(scratch / "index"),
            "GIT_OBJECT_DIRECTORY": str(objects),
            "GIT_ALTERNATE_OBJECT_DIRECTORIES": str((repo / "objects").resolve()),
        }

        def call(*args, data=None, exclude=None):
            outcome = subprocess.run(
                ["git", "-C", repo, "-c", "core.hooksPath=/dev/null", *args],
                input=data,
                capture_output=True,
                env=env,
                timeout=90,
            )
            if outcome.returncode:
                if exclude and outcome.returncode in (1, 128):
                    # Invalid diffs are a screening result. Fail the build on broken object stores.
                    if any(
                        m in outcome.stderr
                        for m in (
                            b"does not match index",
                            b"patch failed",
                            b"corrupt patch",
                            b"patch does not apply",
                            b"already exists",
                            b"does not exist",
                            b"not in index",
                            b"invalid path",
                            b"unrecognized input",
                            b"No valid patches",
                            b"lacks filename",
                            b"git diff header lacks filename",
                            b"lacks context",
                            b"binary patch",
                        )
                    ):
                        raise Excluded(exclude)
                raise RuntimeError((args[0], outcome.stderr[:240]))
            return outcome.stdout

        def apply(text, reason):
            call("apply", "--cached", "--whitespace=nowarn", "-", data=text.encode(), exclude=reason)
            return dict(entries(call("diff", "--cached", *RAW_OPTS, base)))

        call("read-tree", base)
        tests = apply(test_patch, "test_patch_failed")
        combined = apply(patch, "fix_patch_failed")
        if not tests or not tests.items() < combined.items():
            raise Excluded("nonseparable_patches")
        if any(
            mode not in (b"000000", b"100644", b"100755")
            for change in combined.values()
            for mode in change[1:].split()[:2]
        ):
            raise Excluded("special_path")
        return tests, combined


def locate(repo, graph, r, patches):
    order, dates, revisions, changes, totals = graph
    if r["base"] not in order:
        return dict(status="off_first_parent")
    pos = order[r["base"]]
    result = dict(start=pos, base_time=dates[pos])
    try:
        tests, combined = reconstruct(repo, r["base"], *patches)
    except Excluded as e:
        return dict(result, status=str(e))
    matches = set.intersection(*(set(changes.get(item, ())) for item in combined.items()))
    candidates = [x for x in matches if x > pos]
    if len(candidates) != 1:
        return dict(result, status="ambiguous" if candidates else "no_landing")
    end = candidates[0]
    state = "verified" if dates[end] > max(dates[pos], r["created"]) else "clock_conflict"
    return dict(
        result,
        status=state,
        end=end,
        landing=revisions[end],
        landed=dates[end],
        other_files=totals[end] - len(combined),
        test_paths=sorted(tests),
        paths=sorted(combined.keys() - tests.keys()),
    )


def batch(raw, workers=2, only=None):
    datasets(raw)
    catalogued = catalog(raw)
    mirrors = {k: (repo, tip) for k, repo, tip in repositories(raw) if not only or k in only}
    targets = defaultdict(list)
    for key, r in catalogued.items():
        if r["repo"] in mirrors and not r["flags"]:
            targets[r["repo"]].append(key)
    keys = {k for ids in targets.values() for k in ids}
    patches = {}
    for s, path, index, row in parquet_rows(raw, select=keys):
        key = row["instance_id"].lower()
        rec = catalogued[key]
        if [s, path, index] != rec["origin"]:
            continue
        if rec["code"] != digest(row["patch"].encode()) or rec["tests"] != digest(
            row["test_patch"].encode()
        ):
            raise ValueError("Patch drift")
        patches[key] = row["test_patch"], row["patch"]
    if patches.keys() != keys:
        raise ValueError("Missing records")

    folder = raw / "landings"
    folder.mkdir(exist_ok=True)
    with ThreadPoolExecutor(max_workers=workers) as pool:
        for i, (name, (repo, tip)) in enumerate(mirrors.items(), 1):
            ids = targets[name]
            out = folder / (name.replace("/", "__") + ".jsonl")
            if not ids:
                out.write_text("")
                continue
            graph = history(repo, tip)

            def check(key):
                return dict(id=key, **locate(repo, graph, catalogued[key], patches[key]))

            rows = list(pool.map(check, ids))
            out.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))
            print(i, name, len(ids), dict(Counter(r["status"] for r in rows)), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only", nargs="+")
    args = parser.parse_args()
    batch(args.raw.resolve(), args.workers, args.only)
