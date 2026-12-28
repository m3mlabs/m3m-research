"""Deduplicate problem/patch/test bundles and quarantine ambiguous releases."""

import argparse
import json
import re
from collections import Counter, defaultdict
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.compute as pc
import pyarrow.parquet as pq

from field_lab.history import digest

from .sources import FULL_NAME, RAW, SHA, datasets, inputs, traces

LABELS = ("FAIL_TO_PASS", "PASS_TO_PASS")
PUBLIC = ("repo", "created_at", "instance_id", "base_commit", "problem_statement")
KEYS = (*PUBLIC, "patch", "test_patch")
IDENTITY = ("base", "created", "request", "code", "tests", *LABELS)
PRIORITY = ("verified", "bench", "multi", "rebench", "v2", "vibe")


def encode(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def timestamp(value):
    dt = datetime.fromisoformat(value)
    return int((dt if dt.tzinfo else dt.replace(tzinfo=UTC)).timestamp())


def identifier(row):
    name = row["repo"].lower()
    key = row["instance_id"].lower()
    if not (
        FULL_NAME.fullmatch(name)
        and re.fullmatch(re.escape(name.replace("/", "__")) + "-[0-9]+", key)
        and SHA.fullmatch(row["base_commit"])
    ):
        raise ValueError(f"Malformed identity {key}")
    return key


def parquet_rows(raw, *, labels=False, select=None):
    """Use exact file offsets for private rehydration. Never substitute a PR description."""
    for source, path, _, _ in inputs(raw):
        if path.suffix != ".parquet" or source == "chain":
            continue
        reader = pq.ParquetFile(path)
        columns = [*KEYS]
        if labels:
            columns.extend(LABELS)
        if "language" in reader.schema_arrow.names:
            columns.append("language")
        offset = 0
        for batch in reader.iter_batches(columns=columns, batch_size=64):
            keys = batch["instance_id"].to_pylist()
            signatures = {}
            if labels and select is None:
                # Avoid Python objects for millions of regression selectors. Compare order too.
                for field in LABELS:
                    signatures[field] = pc.binary_join(batch[field], "\0")
            for i, key in enumerate(keys):
                if select is not None and key.lower() not in select:
                    continue
                row = {k: batch[k][i].as_py() for k in columns if k not in signatures}
                for field, sig in signatures.items():
                    row[field] = (
                        len(batch[field][i]) if batch[field][i].is_valid else 0,
                        digest((sig[i].as_py() or "").encode()),
                    )
                yield source, path.name, offset + i, row
            offset += len(batch)


def read_one(raw, record, *, grading=False):
    """Only the request goes into the brief. Grading data belongs outside the reader mount."""
    src, filename, idx = record["origin"]
    path = next(p for s, p, _, _ in inputs(raw) if s == src and p.name == filename)
    cols = ["instance_id", "base_commit", "problem_statement"]
    if grading:
        cols.extend(("patch", "test_patch", *LABELS))
    for batch in pq.ParquetFile(path).iter_batches(columns=cols, batch_size=128):
        if idx < len(batch):
            row = batch.slice(idx, 1).to_pylist()[0]
            if (
                row["instance_id"].lower() != record["id"]
                or row["base_commit"] != record["base"]
                or digest(row["problem_statement"].encode()) != record["request"]
            ):
                raise ValueError("Request no longer matches catalog")
            return row
        idx -= len(batch)
    raise ValueError("Unknown row")


def describe(src, file, i, r):
    key = identifier(r)
    prompt = r["problem_statement"] or ""
    flags = []
    if not prompt.strip():
        flags.append("blank")
    if not all((r[f] or "").strip() for f in ("patch", "test_patch")) or not r["FAIL_TO_PASS"][0]:
        flags.append("missing_oracle")
    if not r["PASS_TO_PASS"][0]:
        flags.append("no_regression_controls")
    if re.search(r"(?im)^diff --git |^@@ -\d|/pull/" + key.rsplit("-", 1)[1] + r"\b", prompt):
        flags.append("inspect_solution_hint")
    return dict(
        id=key,
        repo=r["repo"].lower(),
        origin=[src, file, i],
        base=r["base_commit"],
        created=timestamp(r["created_at"]),
        request=digest(prompt.encode()),
        code=digest((r["patch"] or "").encode()),
        tests=digest((r["test_patch"] or "").encode()),
        language=r.get("language") or ("unspecified" if src == "multi" else "python"),
        flags=flags,
        **{field: r[field] for field in LABELS},
    )


def reconcile(rows, histories):
    groups = defaultdict(list)
    identical = defaultdict(set)
    prompts = defaultdict(set)
    for r in rows:
        groups[r["id"]].append(r)
        identical[r["base"], r["code"]].add(r["id"])
        prompts[r["request"]].add(r["id"])
    for key, versions in sorted(groups.items()):
        versions.sort(key=lambda v: PRIORITY.index(v["origin"][0]))
        r = versions[0].copy()
        r["flags"] = list(r["flags"])
        r["sources"] = [v["origin"][0] for v in versions]
        if "unspecified" == r["language"] and len(versions) > 1:
            r["language"] = versions[-1]["language"]
        r["trace"] = histories.get(key)
        different = [k for k in IDENTITY if any(v[k] != r[k] for v in versions[1:])]
        if different:
            r["flags"].append("variant")
            r["conflicts"] = different
        shared = sorted(
            {v["base"] + ":" + v["code"] for v in versions if len(identical[v["base"], v["code"]]) > 1}
        )
        if shared:
            r["shared_fixes"] = shared
            r["flags"].append("reused_fix")
        if any(len(prompts[v["request"]]) > 1 for v in versions):
            r["flags"].append("repeated_request")
        yield r


def sequences(raw, records):
    groups = pq.read_table(raw / "chain-unique.parquet").to_pylist()
    extra = []
    for row in groups:
        fixes = sorted(row["bug_fixes"], key=lambda x: x["order"])
        if [x["order"] for x in fixes] != list(range(1, row["length"] + 1)):
            raise ValueError("Unexpected sequence")
        days = [item["date"] for item in fixes]
        extra.append(
            dict(
                id=row["continuous_id"],
                repo=row["repo"].lower(),
                source=row["source"],
                ids=[x["swebench_instance_id"].lower() for x in fixes],
                bases=[x["commit_hash"] for x in fixes],
                shared=row["base_commit"],
                tied=len(set(days)) != len(days),
                date_order=days == sorted(days),
            )
        )
    counts = Counter(key for seq in extra for key in seq["ids"])
    stats = dict(
        sequences=len(extra),
        occurrences=counts.total(),
        ids=len(counts),
        projects=len({seq["repo"] for seq in extra}),
        also_catalog=len(counts.keys() & records.keys()),
        repeated_ids=sum(n > 1 for n in counts.values()),
        shared_between_sequences=sum(any(counts[key] > 1 for key in seq["ids"]) for seq in extra),
        tied_dates=sum(seq["tied"] for seq in extra),
        out_of_order=sum(not seq["date_order"] for seq in extra),
        differs_from_first_base=sum(seq["bases"][0] != seq["shared"] for seq in extra),
    )
    return stats, extra


def catalog(raw):
    return {r["id"]: r for r in map(json.loads, (raw / "catalog.jsonl").read_text().splitlines())}


def build(raw):
    datasets(raw)
    links = traces(raw)
    rows = (describe(*item) for item in parquet_rows(raw, labels=True))
    records = {r["id"]: r for r in reconcile(rows, links)}
    stats, extra = sequences(raw, records)
    (raw / "chains.jsonl").write_text("".join(encode(r) + "\n" for r in extra))
    (raw / "catalog.jsonl").write_text("".join(encode(r) + "\n" for r in records.values()))
    values = records.values()
    counts = Counter(s for r in values for s in r["sources"])
    report = dict(
        rows=counts.total(),
        releases=counts,
        unique_ids=len(records),
        repos=len({r["repo"] for r in values}),
        overlap_rows=counts.total() - len(records),
        duplicate_groups=len({g for r in values for g in r.get("shared_fixes", [])}),
        clean=sum(not r["flags"] for r in values),
        flags=Counter(flag for r in values for flag in r["flags"]),
        by_language=Counter(r["language"] for r in values),
        histories=len(links),
        matched=len(links.keys() & records.keys()),
        own_trajectory=sum(r["trace"] is not None and "vibe" in r["sources"] for r in values),
        chain=stats,
    )
    (raw / "inventory.json").write_text(encode(report) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    print(json.dumps(build(parser.parse_args().raw), indent=2, sort_keys=True))
