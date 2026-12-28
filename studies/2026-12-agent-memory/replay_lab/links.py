"""Produce evaluator-only leads. Never use a later edit to decide which history the agent sees."""

import argparse
import re
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git

from .catalog import encode
from .sources import RAW, repositories
from .timeline import DAY, dated, load, visible

EXT = set(
    ".py .ts .js .jsx .tsx .go .rs .php .cs .dart .swift .scala .jl .ex .exs .kt .r .java .vy .mjs .cjs .h .cc .cpp .c".split()
)
EXCLUDE = re.compile(
    r"(^|/)(?:tests?|testing|testdata|__tests__|specs?|docs?|examples?|fixtures?|vendor|benchmarks?)(/|$)",
    re.I,
)
HUNK = re.compile(rb"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")
BLAME = re.compile(rb"^([0-9a-f]{40}) (\d+) (\d+) (\d+)$", re.M)


def source_path(p):
    f = Path(p)
    return (
        f.suffix.lower() in EXT
        and not EXCLUDE.search(p)
        and not re.search(r"(^test_|^setup\.py$|^conftest\.py$|[_\.]test\.|\.spec\.)", f.name, re.I)
    )


def touched(patch):
    """Old line -> inserted range (half open). Ignore blanks, punctuation and common comments."""
    old = {}
    pos = None
    for ln in patch.split(b"\n"):
        if match := HUNK.match(ln):
            pos = int(match[1])
            stop = pos + int(match[2] or 1)
            start = int(match[3])
            end = start + int(match[4] or 1)
        elif pos is not None and pos < stop and ln.startswith(b"-"):
            content = ln[1:].strip()
            if re.search(rb"[A-Za-z0-9_]{3}", content) and not content.startswith(
                (b"#", b"//", b"/*", b"* ", b"<!--")
            ):
                old[pos] = (start, end)
            pos += 1
    return old


def ranges(lines):
    args = []
    for i in sorted(lines):
        if not args or i > args[-1][1] + 1:
            args.append([i, i])
        else:
            args[-1][1] = i
    return [s for a, b in args for s in ("-L", f"{a},{b}")]


def origins(blame, lines, lookup):
    seen = set()
    for match in BLAME.finditer(blame):
        rev = match[1].decode()
        first, at, count = map(int, match.groups()[1:])
        for i in range(at, at + count):
            if i in lines:
                if i in seen:
                    raise ValueError("Duplicate blame result")
                seen.add(i)
                if rev in lookup:
                    yield dict(previous=lookup[rev], was=first + i - at, old=i, added=lines[i])
    if len(seen) != len(lines):
        raise ValueError("Missing blame range")


def trace(repo, current, path, lookup):
    rev = current["landing"]
    patch = git(
        repo,
        "--literal-pathspecs",
        "diff",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--unified=0",
        rev + "^1",
        rev,
        "--",
        path,
    )
    lines = touched(patch)
    if not lines:
        return []
    out = git(
        repo,
        "--literal-pathspecs",
        "blame",
        "--incremental",
        "--no-follow",
        "--first-parent",
        *ranges(lines),
        current["base"],
        "--",
        path,
    )
    return [dict(w, path=path) for w in origins(out, lines, lookup)]


def plans(records, targets=None):
    by_repo = defaultdict(list)
    for row in dated(records):
        by_repo[row["repo"]].append(row)
    for name, group in sorted(by_repo.items()):
        for original in group:
            if targets is not None and original["id"] not in targets:
                continue
            c = original if targets is None else targets[original["id"]]
            history = visible(group, c)
            older = [p for p in history if p["available"] + 7 * DAY <= c["created"]]
            overlap = defaultdict(dict)
            for p in older:
                for path in set(c["paths"]) & set(p["paths"]):
                    if source_path(path):
                        overlap[path][p["landing"]] = p["id"]
            info = dict(
                id=c["id"],
                repo=name,
                prior=len(history),
                aged=len(older),
                half_year=sum(p["available"] + 180 * DAY <= c["created"] for p in history),
                with_trace=sum(p["trace"] for p in history),
                same_file=sorted(set(k for paths in overlap.values() for k in paths.values())),
                file_paths=sorted(overlap),
            )
            yield c, overlap, info


def chains(key, links):
    # B replaced lines of A in one hunk. C now touches an inserted line from that particular hunk.
    hits = []
    seen = set()
    for bc in links[key]["witnesses"]:
        b = bc["previous"]
        if b not in links:
            continue
        for ab in links[b]["witnesses"]:
            a = ab["previous"]
            start, end = ab["added"]
            if ab["path"] == bc["path"] and start <= bc["was"] < end and (a, b) not in seen:
                hits.append(
                    dict(
                        a=a,
                        b=b,
                        path=ab["path"],
                        a_line=ab["was"],
                        b_line=bc["was"],
                        before_b=ab["old"],
                        before_c=bc["old"],
                    )
                )
                seen.add((a, b))
    return hits


def scan(raw, workers, opening=False):
    records = load(raw)
    repos = {k: path for k, path, tip in repositories(raw)}
    targets = None
    if opening:
        from .opening import assignments

        targets = {r["id"]: r for r in assignments(raw, records)}

    def check(args):
        r, overlap, info = args
        hits = []
        for path in sorted(overlap):
            hits.extend(trace(repos[r["repo"]], r, path, overlap[path]))
        info["witnesses"] = sorted(hits, key=lambda e: (e["previous"], e["path"], e["old"]))
        return info

    with ThreadPoolExecutor(max_workers=workers) as pool:
        leads = {r["id"]: r for r in pool.map(check, plans(records, targets))}
    for key, row in leads.items():
        row["chains"] = chains(key, leads)
    for r in leads.values():
        leads[r["id"]]["order"] = digest(("m3m-source-screen-01/" + r["id"]).encode())
    path = "opening-leads.jsonl" if opening else "leads.jsonl"
    (raw / path).write_text("".join(encode(leads[k]) + "\n" for k in sorted(leads)))
    print(
        len(leads),
        dict(
            Counter(
                k
                for r in leads.values()
                for k in ("prior", "half_year", "same_file", "witnesses", "chains", "with_trace")
                if r[k]
            )
        ),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--opening", action="store_true")
    args = parser.parse_args()
    scan(args.raw.resolve(), args.workers, args.opening)
