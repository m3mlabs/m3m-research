"""Reconstruct the exact pre-opening lines behind the existing calendar citations."""

import argparse
import hashlib
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from replay_lab.opening import assignments
from replay_lab.sources import RAW, repositories
from replay_lab.timeline import load
from review.distance import FILE, SOURCE, P, calendar, docket, inspections, key

from .score import lines

HOMES = {
    "content-review": "dossiers",
    "exposure-review": "exposure-docs",
    "path-review": "path-docs",
    "inspection": "inspection-docs",
}


def sha(data):
    return hashlib.sha256(data).hexdigest()


def document(section):
    # content.before numbers text using splitlines. sed counts LF only.
    result = []
    ls = section.decode(errors="replace")
    values = ls.splitlines()
    chunks = ls.splitlines(keepends=True)
    assert len(values) == len(chunks)
    pos = 1
    for line, chunk in zip(values, chunks, strict=True):
        result.append((line, pos))
        pos += chunk.count("\n")
    return result


def verify_home(folder, pair, files, new):
    series = pair["census"]
    i = int(pair["number"])
    raw = (folder / HOMES[series] / f"{i:03d}.json").read_bytes()
    assert sha(raw) == pair["sha256"]
    check = json.loads(raw)
    assert key(check) == key(pair) and check["checkout"] == new["base"]
    body = check["documents"]["B"]
    assert body == [s[0] for s in files]
    locations = []
    for ref in docket(pair):
        index = int(ref[1:]) - 1
        value, location = files[index]
        assert value.strip() and body[index] == value
        locations.append(dict(ref=ref, text=sha(value.encode()), **location))
    assert locations
    return dict(
        id=new["id"],
        earlier=pair["earlier"],
        dossier=pair["sha256"],
        origin=SOURCE[series],
        number=i,
        revision=new["base"],
        citations=locations,
    )


def build(folder):
    sampled = inspections()
    roots = {name: repo for name, repo, _ in repositories(RAW)}
    metadata = {j["id"]: j for j in assignments(RAW, load(RAW))}
    openings = calendar()
    jobs = {}
    for row in sampled:
        jobs.setdefault(row["id"], []).append(row)

    def one(name):
        brief = openings[name]
        job = metadata[name]
        rev = job["base"]
        mirror = roots[job["repo"]]
        assert rev == brief["commit"]
        paths = {c["path"]: c for c in brief["cells"]}
        checked = set()
        available = set()
        if name in jobs:
            available.update(git(mirror, "ls-tree", "-rz", "--name-only", rev).decode().split("\0"))
            available &= set(job["paths"] + job["test_paths"])
        files = []
        for path in sorted(set(paths) | available):
            data = git(mirror, "show", rev + ":" + path)
            digest = sha(data)
            if path in paths:
                assert digest == paths[path]["sha"]
                checked.add(path)
            if path not in available or b"\x00" in data:
                continue
            cell = dict(path=path, sha=digest, test=int(path in job["test_paths"]))
            files.append(("FILE " + path, dict(line=0, **cell)))
            for s, i in document(data):
                files.append((s, dict(line=i, **cell)))
        assert len(checked) == len(brief["cells"])
        return len(checked), [verify_home(folder, pair, files, job) for pair in jobs.get(name, [])]

    with ThreadPoolExecutor(3) as pool:
        verified = list(pool.map(one, sorted(openings)))
    count = sum(n for n, _ in verified)
    objects = [pair for _, entries in verified for pair in entries]
    assert count == 1419 and len(objects) == len(sampled)
    objects.sort(key=key)

    # Independently treat newline bytes as sed does. Disallow mapping a citation
    # to a substring of a physical line or to a generated FILE header.
    sources = {}
    for row in objects:
        mirror = roots[metadata[row["id"]]["repo"]]
        for loc in row["citations"]:
            spec = row["revision"] + ":" + loc["path"]
            if spec not in sources:
                raw = git(mirror, "cat-file", "blob", spec)
                assert sha(raw) == loc["sha"]
                sources[spec] = raw.split(b"\n")
            assert loc["line"] > 0
            physical = sources[spec][loc["line"] - 1].rstrip(b"\r")
            assert sha(physical) == loc["text"], (spec, loc["line"])
    lines(P / FILE, objects)
    print(len(openings), "openings,", count, "regions,", len(objects), "cited pairs")


def check():
    assert document(b"a\rb\nc\r\nd") == [("a", 1), ("b", 1), ("c", 2), ("d", 3)]
    assert document(b"z\n") == [("z", 1)]


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=Path(".."))
    check()
    build(parser.parse_args().root.resolve())
