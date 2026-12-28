"""Withdraw one historical repair block. No repair agent or agent answer is involved."""

import argparse
import csv
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from replay_lab.catalog import LABELS
from replay_lab.controls import judge

from .adjudicate import calibration, identifier, test
from .collect import write
from .design import ROOT
from .gate import permit
from .local import packets
from .real import population, runtime
from .represent import historical_files
from .score import get, table
from .survival import check_env


def blocks(old, new, origin):
    a = {k: s.splitlines(keepends=True) for k, s in old.items()}
    b = {k: s.splitlines(keepends=True) for k, s in new.items()}
    groups = [
        (k, i, j, m, n)
        for k in sorted(old)
        for op, i, j, m, n in SequenceMatcher(None, a[k], b[k], autojunk=False).get_opcodes()
        if op != "equal"
    ]
    hits = [t for t in groups if t[0] == origin["path"] and t[1] < origin["here"] <= t[2]]
    if not hits:
        return []
    (target,) = hits

    def size(t):
        _, i, j, m, n = t
        return j - i + n - m

    def order(t):
        return (abs(size(t) - size(target)), t[0] != target[0], t[0], t[1], t[3])

    def variant(role, t):
        k, i, j, m, n = t
        body = b[k][:m] + a[k][i:j] + b[k][n:]
        edited = new | {k: "".join(body)}
        if edited == new or (len(groups) == 1 and edited != old):
            raise ValueError("Incorrect reversal")
        return (
            dict(role=role, path=k, old_offset=i, remove=j - i, new_offset=m, insert=n - m),
            edited,
        )

    values = [(dict(role="accepted"), new), variant("linked", target)]
    rest = sorted(set(groups) - {target}, key=order)
    if rest:
        values.append(variant("other", rest[0]))
    return [(q | {"blocks": len(groups)}, files) for q, files in values]


def summarize(item, before, post):
    if not before:
        return dict(status="control")
    verdict = judge(item["spec"], before, post)
    result = {"result_hash": identifier(post)}
    if post.get("error"):
        return result | dict(status=post["error"])
    formerly, now = before["outcomes"], post["outcomes"]
    failing, prior = map(lambda v: set(item["spec"][v]), LABELS)
    keep = {k for k in formerly if formerly[k] == "passed"}
    failed = {k for k in now if now[k] == "failed"}
    return result | dict(
        status=verdict["status"],
        added_failures=len(failing & failed),
        prior_failures=len(prior & failed),
        other_failures=len(failed - failing - prior),
        missing=verdict["missing"],
        lost=verdict["lost"],
        unexpected_missing=len(keep - prior - now.keys()),
    )


def classify(x, y):
    if x != y:
        return "unstable"
    if x["status"] in ("SyntaxError", "IndentationError"):
        return "syntax"
    if x["status"] == "reproduced":
        return "passes"
    if x["status"] == "control":
        return "control"
    if x.get("added_failures", 0):
        return "new+prior" if x["prior_failures"] else "new"
    if x.get("prior_failures", 0):
        return "prior"
    if x.get("other_failures", 0):
        return "other"
    return x["status"]


def run(directory, root, out, prepare, workers):
    out.mkdir(parents=True, exist_ok=True)
    with (ROOT / "paper/windows.csv").open() as stream:
        population_flags = {r["id"]: int(r["directly_modified"]) for r in csv.DictReader(stream)}
    items = population()
    cohort, _ = packets(directory)
    assert items.keys() == cohort.keys() == population_flags.keys() and len(items) == 167
    if not prepare:
        check_env(root)

    def one(k):
        item = items[k]
        _, old, new = historical_files(item)
        link = cohort[k]["attribution"]
        changes = blocks(old, new, link)
        assert int(bool(changes)) == population_flags[k]
        if not changes:
            return []
        if not all(permit(out, "Write", {"file_path": p}) for p in new):
            raise ValueError(("File outside scope", k))
        if not prepare:
            args = runtime(item, root)
            before, _ = calibration(directory, k, item, args)
        rows = []
        for info, files in changes:
            meta = dict(
                id=k,
                project=item["meta"]["repo"],
                link_path=link["path"],
                link_line=link["here"],
                file_set=identifier(files),
            )
            if prepare:
                rows.append(meta | info)
                continue
            values = []
            for i in (1, 2):
                path = out / f"{k}.{info['role']}.{i}.json"
                if not path.exists():
                    result = test(args, item, complete_files=files)
                    write(path, dict(file_set=meta["file_set"], post=result))
                saved = get(path)
                assert saved["file_set"] == meta["file_set"]
                values.append(summarize(item, before, saved["post"]))
            x, y = values
            rows.append(
                meta
                | info
                | dict(
                    result=classify(x, y),
                    first=x.get("result_hash"),
                    second=y.get("result_hash"),
                    status_1=x["status"],
                    status_2=y["status"],
                )
                | {k: v for k, v in x.items() if k not in ("result_hash", "status") and x == y}
            )
        if not prepare:
            for r in rows:
                r["calibrated"] = int(rows[0]["result"] == "passes")
        return rows

    rows = []
    with ThreadPoolExecutor(max_workers=workers) as executor:
        for batch in executor.map(one, sorted(items)):
            rows.extend(batch)
    assert sum(r["role"] == "linked" for r in rows) == 60
    print("Matched variations", Counter(r["role"] for r in rows))
    if not prepare:
        table(ROOT / "paper/omissions.csv", rows)
        print(Counter((r["role"], r["result"]) for r in rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--real", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    run(a.real.resolve(), a.envs.resolve(), a.out.resolve(), a.prepare, a.workers)
