"""Check every document boundary, measure archive size, and separate screening leads from reader input."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from tokenizers import Tokenizer

from field_lab.history import digest, git

from .catalog import catalog, encode
from .links import source_path
from .session import archive
from .sources import HERE, RAW, checksum, repositories
from .timeline import dated, load

# Prior pilot projects plus the three timelines examined during dataset development.
DEVELOPMENT = set(
    "python-attrs/attrs psf/black pallets/click django/django pallets/flask pytest-dev/pytest pytest-dev/pytest-xdist fhir/sushi sympy/sympy mpmath/mpmath".split()
)
EMBEDDED = {b".agents", b".claude", b".codex", b".mcp.json", b"AGENTS.md", b"CLAUDE.md"}


def partition(r):
    if r["repo"] in DEVELOPMENT:
        return "development"
    if int(digest(("study-01/" + r["canonical"]).encode())[:12], 16) % 5 == 0:
        return "reserve"
    return "screen"


def tokenizer(path):
    spec = json.loads((HERE.parent / "checkpoint.json").read_text())
    expected = next(f["lfs"]["sha256"] for f in spec["siblings"] if f["rfilename"] == "tokenizer.json")
    if checksum(path) != expected:
        raise ValueError("Wrong tokenizer")
    t = Tokenizer.from_file(str(path))
    t.no_truncation()
    t.no_padding()
    return t


def repository_tree(source, rev):
    rows = git(source, "ls-tree", "-r", "-z", rev).rstrip(b"\0").split(b"\0")
    embedded = symlinks = False
    for row in rows:
        meta, name = row.split(b"\t", 1)
        embedded |= meta.startswith(b"160000 ") or bool(EMBEDDED.intersection(name.split(b"/")))
        symlinks |= meta.startswith(b"120000 ")
    return dict(files=len(rows), embedded=embedded, symlinks=symlinks)


def mentions(text, repo):
    loc = re.findall(r"(?<![\w/#])#([1-9]\d{0,7})\b", text)
    explicit = re.findall(
        r"github\.com/" + re.escape(repo) + r"/(?:pull|issues)/([1-9]\d*)\b", text, re.I
    )
    return {int(x) for x in loc + explicit}


def number(r):
    return int(r["id"].rsplit("-", 1)[1])


def signals(r, events, prior, files):
    refs = {}
    for h in dated(prior):
        refs[number(h)] = h
        refs[int(h["issue"].rsplit("/", 1)[1])] = h

    def matches(text):
        return {refs[i]["id"] for i in mentions(text, r["canonical"]) if i in refs}

    prompt = matches(files["request.txt"])
    before = prompt | matches(files.get("discussion.txt", ""))
    later = set()
    for e in events:
        if e["kind"] != "issue" and r["created"] <= e["at"] <= r["available"]:
            later.update(matches(e["body"]))
    later -= before
    code = {p for p in r["paths"] if source_path(p)}
    cross = {h["id"] for h in prior if h["id"] in before | later and not code.intersection(h["paths"])}
    return dict(
        prompt_refs=sorted(prompt),
        early_refs=sorted(before),
        later_refs=sorted(later),
        cross=sorted(cross),
    )


def task_row(c, group, docs, order, sizes, tokens):
    files, prior = archive(group, docs, c)
    if order[c["base"]] != c["start"] or order[c["landing"]] != c["end"] or c["end"] <= c["start"]:
        raise ValueError("History changed")
    if any(
        order[p["landing"]] > order[c["base"]]
        or p["available"] >= c["created"]
        or p["available"] > c["base_time"]
        or c["id"] == p["id"]
        for p in prior
    ):
        raise ValueError("Earlier task unavailable")
    # Verify the exact exported files and date boundaries independently of the writer.
    if {f"worklog/{r['landing']}.txt" for r in prior} != {f for f in files if f.startswith("worklog/")}:
        raise ValueError("Archive mismatch")
    count = 0
    worklog_bytes = 0
    documents = 0
    traces = 0
    hashes = {}
    for name, text in files.items():
        fp = digest(text.encode())
        hashes[name] = fp
        if not name.startswith("worklog/"):
            continue
        if fp not in sizes:
            sizes[fp] = len(tokens.encode(text, add_special_tokens=False).ids)
        count += sizes[fp]
        worklog_bytes += len(text.encode())
    for p in prior:
        traces += p["trace"]
        documents += sum(e["at"] < c["created"] and e["at"] <= c["base_time"] for e in docs[p["id"]])
    lower = {p["id"] for p in group if p["trace"] and "pr" in p and number(p) < number(c)}
    blocked = lower - {p["id"] for p in prior}
    outside = {p["id"] for p in group if p["id"] in blocked and p["end"] > c["start"]}
    if c["pr"] in files["request.txt"].splitlines() or f"worklog/{c['landing']}.txt" in files:
        raise ValueError("Unexpected target in archive")
    return dict(
        id=c["id"],
        partition=partition(c),
        archive_tasks=len(prior),
        requests=sum(t["request_status"] == "dated" for t in prior),
        prior_traces=traces,
        document_count=documents,
        document_hash=digest(encode(hashes).encode()),
        worklog_bytes=worklog_bytes,
        worklog_tokens=count,
        lower=len(lower),
        ineligible=len(blocked),
        after_base=len(outside),
        **signals(c, docs[c["id"]], prior, files),
    )


def build(raw, path):
    groups = defaultdict(list)
    for r in load(raw):
        groups[r["repo"]].append(r)
    known = catalog(raw)
    tok = tokenizer(path)
    sizes = {}
    checked = []
    leads = {r["id"]: r for r in map(json.loads, (raw / "leads.jsonl").read_text().splitlines())}
    for name, repo, tip in repositories(raw):
        if name not in groups:
            continue
        docs = json.loads((raw / "events" / (name.replace("/", "__") + ".json")).read_text())
        order = {
            sha: i
            for i, sha in enumerate(
                git(repo, "rev-list", "--first-parent", "--reverse", tip).decode().splitlines()
            )
        }
        for c in dated(groups[name]):
            rec = task_row(c, groups[name], docs, order, sizes, tok)
            if rec["requests"] != leads[c["id"]]["prior"]:
                raise ValueError("Earlier dated requests disagree")
            rec["vibe"] = "vibe" in known[c["id"]]["sources"]
            checked.append(dict(rec, **repository_tree(repo, c["base"])))
        print(name, len(checked), flush=True)
    if {r["id"] for r in checked} != leads.keys():
        raise ValueError("Incomplete archive")
    (raw / "archive-audit.jsonl").write_text(
        "".join(encode(r) + "\n" for r in sorted(checked, key=lambda x: x["id"]))
    )
    print(len(checked), Counter(r["partition"] for r in checked))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument(
        "--tokenizer", type=Path, default=HERE.parent / "models/Qwen4-35B-A3B-4bit/tokenizer.json"
    )
    args = p.parse_args()
    build(args.raw, args.tokenizer)
