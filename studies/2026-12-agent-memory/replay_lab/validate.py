"""Verify changed diffs again and exercise a full sealed Git export per eligible project."""

import argparse
import tempfile
import unicodedata
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest, git

from .audit import EMBEDDED
from .catalog import catalog, encode, parquet_rows
from .landing import reconstruct
from .opening import adjust, table
from .session import checkout
from .sources import RAW, datasets, repositories
from .timeline import dated, load


def normalized(name):
    return unicodedata.normalize("NFD", name).casefold()


def safe_link(path, links):
    prefix = path.split("/")[:-1]
    remaining = links[path].split("/")
    count = 0
    while remaining:
        part = remaining.pop(0)
        if part == "..":
            if not prefix:
                return False
            prefix.pop()
        elif part not in (".", ""):
            if normalized(part) == ".git":
                return False
            prefix.append(part)
            current = "/".join(prefix)
            if current in links:
                count += 1
                if count > 40 or links[current].startswith("/"):
                    return False
                remaining = links[current].split("/") + remaining
                prefix.pop()
    return not links[path].startswith("/")


def safety(repo, rev):
    tree = git(repo, "ls-tree", "-rz", rev)
    names = {}
    links = {}
    for row in tree.rstrip(b"\0").split(b"\0"):
        meta, key = row.split(b"\t", 1)
        name = key.decode("utf-8")
        parts = name.split("/")
        if any(normalized(p) in (".git", "..", ".", "") for p in parts):
            return "special_name"
        for i in range(len(parts)):
            path = "/".join(parts[: i + 1])
            if names.setdefault(normalized(path), path) != path:
                return "collision"
        mode, _, oid = meta.split()
        if mode == b"160000" or EMBEDDED.intersection(key.split(b"/")):
            return "embedded"
        if mode == b"120000":
            links[name] = git(repo, "cat-file", "blob", oid.decode()).decode()
    if any(not safe_link(k, links) for k in links):
        return "unsafe_link"
    return "checked"


def queue(rows, cuts):
    """Freeze desk review before mount checks. Retain blocked cases and record why."""
    pool = []
    for t in rows:
        key = t["id"]
        info = cuts[key].get("audit")
        if info and info["partition"] == "screen" and not info["embedded"] and not t["partial"]:
            pool.append(key)
    return sorted(pool, key=lambda k: digest(("m3m-source-screen-01/" + k).encode()))


def validate(raw, workers):
    datasets(raw)
    rows = dated(load(raw))
    cuts = table(raw)
    inventory = catalog(raw)
    mirrors = {name: repo for name, repo, _ in repositories(raw)}
    moved = {k for k, v in cuts.items() if v["state"] == "rewound"}
    diffs = {
        r["instance_id"].lower(): (r["test_patch"], r["patch"])
        for s, p, i, r in parquet_rows(raw, select=moved)
        if inventory[r["instance_id"].lower()]["origin"] == [s, p, i]
    }
    if diffs.keys() != moved:
        raise ValueError("Missing historical patch")

    def check(t):
        key = t["id"]
        cut = cuts[key]
        repo = mirrors[t["repo"]]
        if "audit" not in cut:
            return dict(id=key, tree="excluded", diff="excluded")
        c = adjust(t, cut)
        status = "embedded" if cut["audit"]["embedded"] else safety(repo, c["base"])
        if key in diffs:
            rec = inventory[key]
            if [digest(p.encode()) for p in diffs[key]] != [rec["tests"], rec["code"]]:
                raise ValueError("Unexpected patch")
            if reconstruct(repo, c["base"], *diffs[key]) != reconstruct(repo, t["base"], *diffs[key]):
                raise ValueError(f"The earlier checkout changed the files affected by {key}")
        return dict(id=key, tree=status, diff="rechecked" if key in diffs else "original")

    with ThreadPoolExecutor(max_workers=workers) as pool:
        checks = {}
        for r in pool.map(check, rows):
            checks[r["id"]] = r
            if len(checks) % 500 == 0:
                print(len(checks), dict(Counter(e["tree"] for e in checks.values())), flush=True)
    order = queue(rows, cuts)
    for rank, key in enumerate(order, 1):
        checks[key]["rank"] = rank
    (raw / "validation.jsonl").write_text("".join(encode(checks[k]) + "\n" for k in sorted(checks)))
    print(len(order), dict(Counter(e["tree"] for e in checks.values())), flush=True)
    targets = {}
    for t in sorted(rows, key=lambda r: digest(("m3m-source-screen-01/" + r["id"]).encode())):
        if checks[t["id"]]["tree"] == "checked" and not t["partial"]:
            targets.setdefault(t["repo"], t)
    with (raw / "exports.jsonl").open("w") as log:
        for i, (project, r) in enumerate(sorted(targets.items()), 1):
            cut = cuts[r["id"]]
            with tempfile.TemporaryDirectory(prefix="replay-pack-") as d:
                dest = Path(d).resolve() / "repo"
                count = checkout(mirrors[project], dest, cut["base"])
                if len(git(dest, "ls-files", "-z").split(b"\0")) - 1 != cut["audit"]["files"]:
                    raise ValueError("Unexpected number of working files")
                print(
                    encode(dict(id=r["id"], repo=project, base=cut["base"], objects=count)),
                    file=log,
                    flush=True,
                )
            if i % 10 == 0:
                print("Git exports", i, flush=True)
    print("Sealed exports", len(targets))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--workers", type=int, default=2)
    args = p.parse_args()
    validate(args.raw.resolve(), args.workers)
