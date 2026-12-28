"""Can we express the actual historical Python change within the displayed evidence?"""

import argparse
import re
import tempfile
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from difflib import SequenceMatcher
from pathlib import Path

from field_lab.history import git
from replay_lab.audit import tokenizer

from .design import ROOT
from .local import packets
from .packets import tag
from .real import population
from .repair import apply, parse
from .score import table
from .survival import change


def sections(item):
    patch = item["spec"]["patch"]
    group = re.split("(?m)(?=^diff --git )", patch)
    parts = {}
    for piece in group:
        if not piece.strip():
            continue
        match = re.match(r"diff --git a/(.*?) b/(.*)\n", piece)
        if not match or match[1] != match[2]:
            raise ValueError("Unknown diff format")
        name = match[1]
        if name.endswith(".py") and name not in item["meta"]["test_paths"]:
            if name in parts or name not in item["meta"]["paths"]:
                raise ValueError("Inconsistent file")
            if Path(name).is_absolute() or ".." in Path(name).parts:
                raise ValueError("Untrusted path")
            parts[name] = piece
    if not parts:
        raise ValueError("Missing Python work")
    return parts


def encode(name, old, new, allowed):
    a, b = old.splitlines(keepends=True), new.splitlines(keepends=True)
    chunks = []
    removed = set()
    hidden = 0
    inserted = 0
    for op, i, j, m, n in SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal":
            continue
        removed.update(range(i + 1, j + 1))
        inserted += n - m
        if i == j:
            if i in allowed:
                i -= 1
                m -= 1
            elif i + 1 in allowed:
                j += 1
                n += 1
            else:
                hidden += 1
                continue
        hidden += len(set(range(i + 1, j + 1)) - allowed)
        if chunks and i <= chunks[-1][1]:
            q, _, p, _ = chunks.pop()
            i, m = q, p
        chunks.append((i, j, m, n))
    text = "".join(
        f"*** {name}:{i + 1}-{j}\n" + "".join(b[m:n]) + "*** end\n" for i, j, m, n in chunks
    )
    return text, removed, inserted, hidden


def historical_files(item):
    t = item["meta"]
    parts = sections(item)
    text = "".join(parts.values())
    old = {}
    with tempfile.TemporaryDirectory(prefix="representation-") as d:
        root = Path(d).resolve()
        for name, part in parts.items():
            if "\n--- /dev/null\n" in part:
                old[name] = ""
                continue
            data = git(item["mirror"], "show", t["base"] + ":" + name)
            old[name] = data.decode()
            (root / name).parent.mkdir(parents=True, exist_ok=True)
            (root / name).write_bytes(data)
        if not change(root, text, False):
            raise ValueError("Historical change no longer applies")
        new = {name: (root / name).read_bytes().decode() for name in parts}
    return parts, old, new


def structure(tok, item, packet):
    t = item["meta"]
    origin = packet["attribution"]
    parts, old, new = historical_files(item)
    text = "".join(parts.values())
    allowed = packet["allowed"]
    details = [encode(k, old[k], new[k], set(allowed.get(k, []))) for k in parts]
    canonical = "".join(s for s, *_ in details)
    missing = sum(h for _, _, _, h in details)
    deleted = {k: v[1] for k, v in zip(parts, details, strict=True)}
    correct = False
    issue = ""
    if missing:
        issue = "window"
    else:
        try:
            edits = parse(canonical, allowed)
            correct = all(apply(old[k], edits.get(k, [])) == new[k] for k in parts)
            if not correct:
                issue = "reconstruction"
        except ValueError as error:
            issue = str(error)
    return dict(
        id=t["id"],
        project=t["repo"],
        queue=int(item["job"]["in_queue"]),
        python_files=len(parts),
        deletions=sum(len(v) for v in deleted.values()),
        additions=sum(n for _, _, n, _ in details),
        applicable=int(correct),
        issue=issue,
        outside=missing,
        canonical_tokens=len(tok.encode(canonical, add_special_tokens=False).ids)
        if correct
        else "",
        patch_digest=tag(text),
        source_tokens=len(tok.encode(packet["source"], add_special_tokens=False).ids),
        directly_modified=int(origin["here"] in deleted.get(origin["path"], set())),
        linked_age_days=(t["created"] - origin["at"]) / 86400,
        archive_contains_origin=int(any(origin["rev"] in hit for hit in packet["hits"])),
    )


def prepare(model, base):
    tok = tokenizer(model / "tokenizer.json")
    items = population()
    cohort, _ = packets(base)
    with ThreadPoolExecutor(3) as pool:
        rows = list(pool.map(lambda k: structure(tok, items[k], cohort[k]), sorted(items)))
    assert len(rows) == 167
    table(ROOT / "paper/windows.csv", rows)
    print(Counter(x["issue"] or "representable" for x in rows))
    print("Prior line changed", sum(x["directly_modified"] for x in rows))
    for lim in [1536, 2560]:
        print("fits", lim, sum(x["applicable"] and x["canonical_tokens"] <= lim for x in rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    prepare(a.model.resolve(), a.out.resolve())
