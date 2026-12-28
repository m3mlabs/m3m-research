"""Evaluator-only coverage and review leads for the unchanged replay queue."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from statistics import median

from field_lab.history import git

from .dataset import index, rows, sheet
from .links import source_path
from .sources import HERE, LOCK, RAW, repositories
from .stream import summarize
from .timeline import DAY, load

# This finds candidate pairs for a reviewer. It is deliberately not a call graph.
IDENT = r"[A-Za-z_][A-Za-z_0-9]{6,}"
DECL = re.compile(
    r"\b(?:defp?|fn|fun|func|function|class|struct|trait|interface)\s+(?:\([^)]*\)\s*)?(" + IDENT + r")\b"
)
ASSIGN = re.compile(
    r"\b(?:const|var|let)\s+(" + IDENT + r")\s*=\s*(?:async\s*)?(?:function|\([^)]*\)\s*=>)"
)
USE = re.compile(r"\b(" + IDENT + r")\s*\(")


def declarations(text):
    if text.lstrip().startswith(("//", "#", "/*", "*", "use function ")):
        return set()
    return set(DECL.findall(text) + ASSIGN.findall(text))


def extract(patch, sign):
    definitions = set()
    calls = set()
    in_hunk = False
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            in_hunk = False
        if line.startswith("@@ "):
            text = line.split("@@", 2)[-1]
            in_hunk = True
        elif in_hunk and line[:1] == sign:
            text = line[1:].strip()
        else:
            continue
        if text.lstrip().startswith(("//", "#", "/*", "*")):
            continue
        names = declarations(text)
        definitions.update(names)
        if not line.startswith("@@ "):
            calls.update(set(USE.findall(text)) - names)
    return {n for n in definitions if not n.startswith("__")}, calls


def patch_signals(repo, r):
    paths = sorted(p for p in r["paths"] if source_path(p))
    result = {"+": {}, "-": {}}
    for p in paths:
        rev = r["landing"]
        diff = git(
            repo,
            "--literal-pathspecs",
            "diff",
            "--no-ext-diff",
            "--no-renames",
            "--no-textconv",
            "--unified=0",
            rev + "^1",
            rev,
            "--",
            p,
        ).decode(errors="replace")
        for sign in result:
            result[sign][p] = extract(diff, sign)
    return result


def candidates(prior, later):
    if prior.keys() & later.keys():
        return
    for a, (defs, calls) in prior.items():
        for b, (defs2, calls2) in later.items():
            for name in sorted(defs & calls2):
                yield a, b, name, "definition_first"
            for name in sorted(calls & defs2):
                yield a, b, name, "call_first"


def present(repo, base, path, name, direction):
    # Require the old site's spelling to survive in the assignment. Code is never executed.
    result = git(repo, "--literal-pathspecs", "ls-tree", "-z", base, "--", path)
    if not result.startswith((b"100644 blob ", b"100755 blob ")):
        return False
    blob = git(repo, "cat-file", "blob", result.split(b"\t")[0].split()[-1].decode()).decode(
        errors="replace"
    )
    for line in blob.splitlines():
        if line.lstrip().startswith(("//", "#", "/*", "*")):
            continue
        declared = declarations(line)
        if direction == "definition_first" and name in declared:
            return True
        if direction == "call_first" and name in USE.findall(line) and name not in declared:
            return True
    return False


def unique_path(repo, base, name, path):
    """Only keep a declaration found in one source file of this checkout."""
    matches = git(repo, "grep", "-n", "-z", "-I", "-F", "-e", name, base, "--")
    locations = set()
    for row in matches.split(b"\n"):
        if not row or row.count(b"\0") < 2:
            continue
        raw, _, line = row.split(b"\0", 2)
        filename = raw.decode(errors="replace").partition(":")[2]
        if source_path(filename):
            text = line.decode(errors="replace")
            if name in declarations(text):
                locations.add(filename)
    return locations == {path}


def read_archive(path):
    with path.open() as f:
        return list(csv.DictReader(f))


def signals(raw, root, workers):
    tasks = index(r for r in read_archive(root / "replay.csv") if r["in_queue"] == "1")
    if len(tasks) != 1000 or {int(t["screen_rank"]) for t in tasks.values()} != set(range(1, 1001)):
        raise ValueError("Queue changed")
    sessions = list(map(json.loads, (root / "replay-stream.jsonl").read_text().splitlines()))
    summarize(sessions)
    reader = index((r for r in sessions if r["role"] == "reader"), tasks)
    writer = {t["slot"]: t for t in sessions if t["role"] == "writer"}
    history = index(load(raw))
    repos = {name: p for name, p, _ in repositories(raw)}

    def inspect(k):
        row = history[k]
        if (
            row["landing"] != tasks[k]["landing"]
            or reader[k]["commit"] != tasks[k]["opening_base"]
            or reader[k]["tree"] != "checked"
            or reader[k]["slot"] != tasks[k]["reader_slot"]
        ):
            raise ValueError("Checkout mismatch")
        return k, patch_signals(repos[row["repo"]], row)

    ids = [k for k, t in tasks.items() if t["reviewable"] == "1"]
    with ThreadPoolExecutor(max_workers=workers) as pool:
        facts = dict(pool.map(inspect, ids))
    result = []
    for key in ids:
        r = reader[key]
        for slot in r["prior"]:
            previous = writer[slot]["id"]
            if history[previous]["available"] + 7 * DAY > history[key]["created"]:
                continue
            for a, b, name, direction in candidates(facts[previous]["+"], facts[key]["-"]):
                repo = repos[history[key]["repo"]]
                if present(repo, r["commit"], a, name, direction) and present(
                    repo,
                    r["commit"],
                    b,
                    name,
                    "definition_first" if direction == "call_first" else "call_first",
                ):
                    if unique_path(repo, r["commit"], name, a if direction == "definition_first" else b):
                        result.append(
                            dict(
                                reader=key,
                                earlier=previous,
                                earlier_path=a,
                                reader_path=b,
                                name=name,
                                direction=direction,
                            )
                        )
    return tasks, history, result


def review_leads(tasks, signals, relations):
    by_pair = defaultdict(list)
    for row in signals:
        by_pair[row["reader"], row["earlier"]].append(row)
    refs = {
        (row["reader"], row["earlier"]): row
        for row in relations
        if row["cross_file"] == "1"
        and row["reader"] in tasks
        and tasks[row["reader"]]["reviewable"] == "1"
    }
    output = []
    for pair in sorted(refs.keys() | by_pair.keys()):
        key, prev = pair
        ref = refs.get(pair, {})
        via = (
            "request"
            if ref.get("issue_reference") == "1"
            else "discussion"
            if ref.get("before_reference") == "1"
            else "later"
            if ref
            else ""
        )
        if pair in by_pair and ref and ref["writer_available"] != "1":
            raise ValueError("Mismatched writer access")
        for evidence in by_pair.get(pair, [{}]):
            output.append(
                dict(
                    reader=key,
                    earlier=prev,
                    project=tasks[key]["project"],
                    writer_eligible=int(bool(evidence) or ref.get("writer_available") == "1"),
                    reference=via,
                    callable=evidence.get("name", ""),
                    direction=evidence.get("direction", ""),
                    earlier_file=evidence.get("earlier_path", ""),
                    reader_file=evidence.get("reader_path", ""),
                )
            )
    return output


def review_sample(tasks, leads, n=100):
    """All leads plus a sample in the original hashed order. Do not send strata to reviewers."""
    flagged = {e["reader"] for e in leads}
    valid = {k for k, t in tasks.items() if t["reviewable"] == "1"}
    if not flagged <= valid or not 0 < n <= len(valid - flagged):
        raise ValueError("Invalid panel")
    ranked = sorted(valid, key=lambda k: int(tasks[k]["screen_rank"]))
    draw = set([k for k in ranked if k not in flagged][:n])
    return [
        dict(
            reader=k,
            slot=tasks[k]["reader_slot"],
            stratum="lead" if k in flagged else "audit",
            sampled=len(flagged) if k in flagged else n,
            eligible=len(flagged) if k in flagged else len(valid - flagged),
        )
        for k in ranked
        if k in flagged | draw
    ]


def coverage(tasks, history, leads, relations):
    links = {r["reader"] for r in relations if r["reader"] in tasks and r["writer_rank"]}
    found = {r["reader"] for r in relations if r["writer_rank"] and int(r["writer_rank"]) <= 5}
    flag = {e["reader"] for e in leads}
    paired = {e["reader"] for e in leads if int(e["writer_eligible"])}
    valid = {k for k, t in tasks.items() if t["reviewable"] == "1"}
    attempts = {k for k in valid if tasks[k]["opening_control"]}
    twice = {k for k in valid if tasks[k]["twice"] == "1"}

    def counts(keys):
        if not keys:
            return {}
        return dict(
            tasks=len(keys),
            projects=len({tasks[k]["project"] for k in keys}),
            languages=len({tasks[k]["language"] for k in keys}),
            worklog_median=median(int(tasks[k]["worklog"]) for k in keys),
            tokens_median=median(int(tasks[k]["tokens"]) for k in keys),
            multiple_sources=sum(sum(source_path(p) for p in history[k]["paths"]) >= 2 for k in keys),
            cross_candidates=len(flag & keys),
            cross_has_writer=len(paired & keys),
            same_line_with_writer=len(links & keys),
            same_line_top_five=len(links & found & keys),
            same_line_short=sum(int(tasks[k]["worklog"]) < 20 for k in links & keys),
        )

    return {
        name: counts(keys)
        for name, keys in (
            ("exportable", valid),
            ("attempted", attempts),
            ("not_attempted", valid - attempts),
            ("repeated", twice),
            ("attempted_without_repeat_pass", attempts - twice),
            ("cross_candidates", flag),
            ("cross_candidates_with_writer", paired),
        )
    }


def build(raw, root, workers, verify):
    tasks, history, signals_found = signals(raw, root, workers)
    relations = read_archive(root / "replay-relations.csv")
    leads = review_leads(tasks, signals_found, relations)
    summary = coverage(tasks, history, leads, relations)
    selected = index((t for t in rows(raw, "catalog") if t["id"] in tasks), tasks)
    origins = Counter(LOCK[t["origin"][0]]["dataset"] for t in selected.values())
    summary["queue_origins"] = dict(origins)
    sample = review_sample(tasks, leads)
    for name, content in [
        ("replay-cross-file.csv", sheet(leads)),
        ("replay-review-sample.csv", sheet(sample)),
        ("replay-qualification.json", json.dumps(summary, indent=2, sort_keys=True) + "\n"),
    ]:
        filename = root / name
        if verify:
            if filename.read_bytes() != content.encode():
                raise ValueError("Changed " + name)
        else:
            filename.write_text(content)
    print(
        len(tasks),
        "original tasks,",
        len(leads),
        "evidence rows,",
        summary["cross_candidates"]["tasks"],
        "distinct review candidates.",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    build(args.raw, HERE.parent / "results", args.workers, args.verify)
