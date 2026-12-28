"""Choose three source blocks with only the dated request and the starting tree."""

import argparse
import json
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

from field_lab.history import digest, git
from log_lab.archive import terms
from replay_lab.links import EXT
from replay_lab.sources import RAW, repositories

from .accumulation import inventory, text_ok
from .collect import write
from .design import ROOT
from .ranking import index
from .score import get, lines

P = ROOT / "paper"


def eligible(repo, rev, tally):
    for entry in git(repo, "ls-tree", "-rlz", rev).rstrip(b"\x00").split(b"\x00"):
        tally["entries"] += 1
        metadata, path = entry.split(b"\t", 1)
        mode, obj, blob, length = metadata.split()
        if obj != b"blob" or mode not in {b"100644", b"100755"}:
            tally["nonregular"] += 1
            continue
        name = path.decode(errors="replace")
        if Path(name).suffix.lower() not in EXT:
            tally["extension"] += 1
        elif not text_ok(name):
            tally["path"] += 1
        elif int(length) > 1048576:
            tally["large"] += 1
        else:
            yield name, blob.decode()


def bodies(repo, keys):
    # Read literal Git objects without filters, diff drivers or a working tree.
    for i in range(0, len(keys), 48):
        group = keys[i : i + 48]
        data = ("\n".join(group) + "\n").encode()
        raw = git(repo, "cat-file", "--batch", data=data)
        pos = 0
        for key in group:
            j = raw.index(b"\n", pos)
            blob, kind, size = raw[pos:j].split()
            assert key.encode() == blob and kind == b"blob"
            start = j + 1
            pos = start + int(size) + 1
            assert raw[pos - 1 : pos] == b"\n"
            yield key, raw[start : pos - 1]
        assert pos == len(raw)


def catalog(name, data):
    if b"\0" in data:
        return "zero", None
    try:
        data.decode()
    except UnicodeDecodeError:
        return "encoding", None
    records, disposition = [], Counter(eligible=1)
    rows = data.split(b"\n")
    if not rows[-1]:
        rows.pop()
    path = terms(name)
    for start in range(0, len(rows), 21):
        end = min(len(rows), start + 21)
        # Hash exactly those bytes, including a final LF if present in the source.
        block = b"\n".join(rows[start:end])
        if end < len(rows) or data.endswith(b"\n"):
            block += b"\n"
        if len(block) > 24000:
            disposition["over"] += 1
            continue
        if not block.decode().strip():
            disposition["blank"] += 1
            continue
        bag = terms(block.decode())
        bag.update(path)
        if not bag:
            disposition["empty"] += 1
            continue
        records.append((start + 1, end, digest(block), bag.total(), bag))
        disposition["tokens"] += bag.total()
    disposition["blocks"] += len(records)
    return disposition, (digest(data), records)


def load_tree(repo, rev, known):
    count = Counter()
    wanted = dict(eligible(repo, rev, count))
    # Retain only the previous tree's unchanged blobs. No later job enters the index.
    cache = {p: known[p] for p in wanted.keys() & known.keys() if known[p][0] == wanted[p]}
    paths = {}
    for name, blob in wanted.items():
        if name not in cache:
            paths.setdefault(blob, []).append(name)
    for key, text in bodies(repo, sorted(paths)):
        for name in paths.pop(key):
            cache[name] = (key, *catalog(name, text))
    assert not paths and set(cache) == set(wanted)
    for _, c, value in cache.values():
        if value is None:
            count[c] += 1
        else:
            count.update(c)
    return cache, count


def rank(tree, count, query):
    n = count["blocks"]
    freq = Counter()
    scale = count["tokens"] / n if n else 1.0
    vocabulary = set(terms(query))
    candidates = []
    for name, (_, _, value) in tree.items():
        if value is None:
            continue
        sha, windows = value
        for first, last, fingerprint, length, bag in windows:
            common = vocabulary & bag.keys()
            if not common:
                continue
            freq.update(common)
            candidates.append((name, sha, first, last, fingerprint, length, bag, common))
    idf = {k: math.log1p((n - nf + 0.5) / (nf + 0.5)) for k, nf in freq.items()}
    best = {}
    for name, sha, first, last, passage, size, bag, common in candidates:
        smooth = 1.2 * (0.25 + 0.75 * size / scale)
        weight = math.fsum(idf[k] * 2.2 * bag[k] / (bag[k] + smooth) for k in common)
        if name in best and best[name]["score"] >= weight:
            continue
        best[name] = dict(
            path=name,
            start=first,
            end=last,
            sha=sha,
            block=passage,
            size=size,
            score=weight,
            hits=sorted((bag[k], freq[k]) for k in common),
        )
    return dict(
        eligible=dict(count),
        query=digest(query.encode()),
        words=len(vocabulary),
        matches=len(candidates),
        matched_files=len(best),
        cells=sorted(best.values(), key=lambda c: (-c["score"], c["path"], c["start"]))[:3],
    )


def project(name, visits, mirror, hashes):
    events = json.loads((RAW / "events" / (name.replace("/", "__") + ".json")).read_text())
    cache = {}
    for r in visits:
        k = r["id"]
        e = next(q for q in events[k] if q["kind"] == "issue")
        at = int(datetime.fromisoformat(r["at"]).timestamp())
        query = e["title"] + "\n" + e["body"]
        assert e["at"] < at and digest(query.encode()) == hashes[k]["query"]
        cache, count = load_tree(mirror, r["commit"], cache)
        yield dict(
            id=k,
            project=name,
            commit=r["commit"],
            at=at,
            written=e["at"],
            **rank(cache, count, query),
        )


def main(out):
    projects, _ = inventory()
    repos = {k: v for k, v, _ in repositories(RAW)}
    hashes = index(P / "search.jsonl")
    out.mkdir(parents=True, exist_ok=True)
    all_rows = []
    for name, visits in sorted(projects.items()):
        dest = out / (name.replace("/", "__") + ".json")
        if not dest.exists():
            write(dest, list(project(name, visits, repos[name], hashes)))
        records = get(dest)
        assert [v["id"] for v in records] == [v["id"] for v in visits]
        all_rows.extend(records)
        print(name, len(all_rows), flush=True)
    assert len(all_rows) == 952
    lines(P / "issue-locations.jsonl", sorted(all_rows, key=lambda v: v["id"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    main(p.parse_args().out)
