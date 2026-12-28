"""Inspect public task and submission boundaries without publishing chat transcripts."""

import argparse
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from field_lab.history import ENV, digest

from .catalog import catalog, encode, parquet_rows
from .sources import LOCK, RAW, traces
from .timeline import compact


def read_blobs(raw, items):
    """Read Git blobs via the pinned tree and hydrate only the locked LFS objects."""
    with subprocess.Popen(
        ["git", "-C", raw / "vibe.git", "cat-file", "--batch"],
        stdout=subprocess.PIPE,
        stdin=subprocess.PIPE,
        env=ENV,
    ) as proc:
        for key, item in sorted(items.items()):
            oid = item["blob"]
            proc.stdin.write((oid + "\n").encode())
            proc.stdin.flush()
            ref, kind, size = proc.stdout.readline().strip().split()
            data = proc.stdout.read(int(size))
            if (
                ref.decode() != oid
                or kind != b"blob"
                or len(data) != int(size)
                or proc.stdout.read(1) != b"\n"
            ):
                raise ValueError("Unexpected Git object")
            if data.startswith(b"version https://git-lfs."):
                expected = LOCK["vibe"]["files"][item["path"]]
                if ("oid sha256:" + expected + "\n").encode() not in data:
                    raise ValueError("Unpinned large object")
                data = (raw / ("vibe-" + Path(item["path"]).name)).read_bytes()
                if digest(data) != expected:
                    raise ValueError("Bad large object")
            yield key, data
        proc.stdin.close()
        if proc.wait():
            raise ValueError("Failed to read history")


def project(data, row):
    msgs = json.loads(data)["messages"]
    requests = [
        compact(m["content"])
        for m in msgs
        if m.get("role") == "user" and isinstance(m.get("content"), str)
    ]
    final = msgs[-1].get("extra", {}) if msgs[-1].get("role") == "exit" else {}
    submission = final.get("submission") or ""
    outcome = final.get("exit_status") == "Submitted" and submission.startswith("diff --git ")

    def appears(field):
        phrase = compact(row[field])
        return bool(phrase) and any(phrase in t for t in requests)

    receipt = dict(
        source_hash=digest(data),
        tool_results=sum(m.get("role") == "tool" for m in msgs),
        prompt_found=appears("problem_statement"),
        possible_label=appears("test_patch") or appears("patch"),
        submitted=outcome,
    )
    if outcome:
        receipt.update(
            proposal_hash=digest(submission.encode()),
            identical=submission == row["patch"],
            files=len(re.findall(r"(?m)^diff --git ", submission)),
        )
    return receipt


def build(raw):
    known = catalog(raw)
    items = traces(raw)
    tasks = {
        r["instance_id"].lower(): r
        for s, f, i, r in parquet_rows(raw, select=set(items))
        if known[r["instance_id"].lower()]["origin"] == [s, f, i]
    }
    if tasks.keys() != items.keys():
        raise ValueError("Unable to identify some tasks")
    with (raw / "trajectory-receipts.jsonl").open("w") as stream:
        summary = Counter()
        for key, data in read_blobs(raw, items):
            info = project(data, tasks[key])
            print(encode(dict(id=key, **info)), file=stream)
            summary["trajectories"] += 1
            for field in ("prompt_found", "possible_label", "submitted", "identical", "tool_results"):
                summary[field] += info.get(field, 0)
    print(encode(summary))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    build(parser.parse_args().raw)
