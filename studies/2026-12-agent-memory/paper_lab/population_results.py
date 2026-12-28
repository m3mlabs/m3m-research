"""Account for the branches of the pre-existing selection process and source overlaps."""

import csv
import json
from collections import Counter
from statistics import median

import pyarrow.parquet as pq

from replay_lab.catalog import catalog
from replay_lab.sources import RAW, inputs

from .design import ROOT
from .effects import DEST, bundle, lines_of, write_summary
from .score import table


def metadata(jobs, sources):
    used = {k: src["origin"] for k, src in sources.items() if k in jobs}
    expected = {(s, file, n): k for k, (s, file, n) in used.items()}
    found = {}
    for src, path, _, _ in inputs(RAW):
        if src not in ("rebench", "v2"):
            continue
        offset = 0
        for block in pq.ParquetFile(path).iter_batches(
            columns=["instance_id", "meta"], batch_size=384
        ):
            for i, key in enumerate(block["instance_id"].to_pylist()):
                n = offset + i
                if (src, path.name, n) not in expected:
                    continue
                k = key.lower()
                assert k == expected[src, path.name, n]
                m = block["meta"][i].as_py()
                if isinstance(m, str):
                    m = json.loads(m)
                if src == "rebench":
                    flags = m.get("llm_score") or {}
                    entry = {
                        f: flags.get(f)
                        for f in ("difficulty_score", "issue_text_score", "test_score")
                    }
                else:
                    flags = m.get("llm_metadata") or {}
                    entry = {f: flags.get(f) for f in ("intent_completeness", "difficulty", "code")}
                    entry["alignment"] = (
                        int(bool(flags.get("test_alignment_issues"))) if flags else None
                    )
                assert k not in found
                found[k] = entry
            offset += block.num_rows
    out = []
    for k, (src, file, n) in sorted(used.items()):
        ref = sources[k]
        out.append(
            dict(
                id=k,
                source=src,
                part=file,
                offset=n,
                code_sha=ref["code"],
                tests_sha=ref["tests"],
                request_sha=ref["request"],
                **found.get(k, {}),
            )
        )
    return out


def count(rows):
    def number(attr):
        return sum(int(r[attr]) > 0 for r in rows)

    return dict(
        n=len(rows),
        projects=len({r["project"] for r in rows}),
        project=dict(Counter(r["project"] for r in rows)),
        languages=dict(Counter(r["language"] for r in rows)),
        sources=dict(Counter(r["data"] for r in rows)),
        partition=dict(Counter(r["partition"] for r in rows)),
        min_open=min(r["opened"] for r in rows),
        max_open=max(r["opened"] for r in rows),
        cut=dict(Counter(r["opening_status"] for r in rows)),
        earlier=number("prior_requests"),
        older=number("six_months"),
        revisit=number("same_file"),
        witness=number("line_changes"),
        two_hops=number("chains"),
        prior_mentioned=number("prompt_refs"),
        archival_docs_median=median(int(r["worklog"]) for r in rows),
        archive_above128k=sum(int(r["tokens"]) > 131072 for r in rows),
        median_tokens=median(int(r["tokens"]) for r in rows),
        control=dict(Counter(r["opening_control"] or "untested" for r in rows)),
        passed_twice=number("twice"),
    )


def main():
    refs = catalog(RAW)
    with open(ROOT / "results/replay.csv") as f:
        frame = [dict(r, data=refs[r["id"]]["origin"][0]) for r in csv.DictReader(f)]
    valid = [r for r in frame if r["opening_status"] in ("original", "rewound")]
    queue = [r for r in valid if int(r["in_queue"])]
    eligible = [r for r in queue if int(r["reviewable"])]
    tried = [r for r in valid if r["opening_control"]]
    public = [r for r in tried if int(r["twice"])]
    portfolio = [r for r in public if int(r["in_queue"])]
    assert {r["id"] for r in valid} == {r["id"] for r in lines_of("search")}
    assert {r["id"] for r in portfolio} == {r["id"] for r in lines_of("field")}
    subsets = dict(
        opening=valid, queue=queue, eligible=eligible, checked=tried, public=public, field=portfolio
    )
    sizes = {k: len(v) for k, v in subsets.items()}
    assert len(frame) == 2902 and list(sizes.values()) == [2168, 1000, 952, 412, 167, 59]
    public_ids = {r["id"] for r in public}
    meta = metadata(public_ids, refs)
    assert {r["id"] for r in meta} == public_ids
    table(DEST / "public-sources.csv", meta)
    results = {label: count(rows) for label, rows in subsets.items()}
    cutoff = dict(
        issues=len(frame),
        opening=dict(Counter(r["opening_status"] for r in frame)),
        projects=len({r["project"] for r in frame}),
        source=dict(Counter(r["data"] for r in frame)),
    )
    support = {
        k: {
            f: dict(Counter(str(r[f]) for r in rows))
            for f in rows[0]
            if f
            in {
                "issue_text_score",
                "test_score",
                "code",
                "intent_completeness",
                "alignment",
                "difficulty",
                "difficulty_score",
            }
        }
        for k, rows in bundle(meta, lambda r: r["source"]).items()
    }
    out = dict(starts=cutoff, metadata=support, **results)
    write_summary("population", out)
    for label, m in results.items():
        print(
            label,
            *(
                m[f]
                for f in (
                    "n",
                    "projects",
                    "median_tokens",
                    "archive_above128k",
                    "witness",
                    "sources",
                )
            ),
        )


if __name__ == "__main__":
    main()
