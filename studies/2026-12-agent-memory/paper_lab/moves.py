"""Find historical moves, look forward only to each path's next touch, then freeze sites."""

import argparse
import hashlib
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from field_lab.history import ENV, git
from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER, YEAR_START, YEAR_STOP, histories, sha
from review.citation_history import limit, production

from .citation_history import sizes, walk
from .collect import write
from .score import get, lines

FILE = {"100644", "100755"}
MAX = 512 * 1024


def discover(repo, events):
    p = subprocess.run(
        [
            "git",
            "-C",
            repo,
            "-c",
            "log.showSignature=false",
            "log",
            "--no-notes",
            "--no-decorate",
            "--first-parent",
            "--diff-merges=first-parent",
            "-M50%",
            "-l1000",
            "--no-textconv",
            "--no-ext-diff",
            "--raw",
            "--no-abbrev",
            "--root",
            "-z",
            "--format=format:@%H%x00",
            events[-1][0],
        ],
        env={**ENV, "LC_ALL": "C"},
        capture_output=True,
        timeout=1800,
    )
    p.check_returncode()
    caution = p.stderr.decode().replace(
        "git: warning: confstr() failed with code 5: couldn't get path of DARWIN_USER_TEMP_DIR; using /tmp instead\n",
        "",
    )
    rename_warnings = caution.count("rename detection was skipped")
    if caution:
        assert rename_warnings and all(
            "rename" in s.lower() or "limit" in s.lower() for s in caution.splitlines()
        ), caution[:300]
    rows = iter(p.stdout.split(b"\0"))
    i = len(events)
    moves = []
    for entry in rows:
        if not entry:
            continue
        if entry.startswith(b"@"):
            i -= 1
            assert entry[1:].decode() == events[i][0]
            continue
        line = entry.removeprefix(b"\n")
        assert line.startswith(b":")
        old, new, lo, hi, kind = line[1:].decode().split()
        path = next(rows).decode()
        if kind.startswith("R"):
            dest = next(rows).decode()
            moves.append((i, path, dest, old, lo, new, hi, int(kind[1:])))
        else:
            assert kind in "AMDT"
    assert i == 0
    return sorted(moves), rename_warnings


def blobs(repo, objects):
    size = sizes(repo, objects)
    todo = [o for o in sorted(objects) if size[o] <= MAX]
    content = {}
    while todo:
        batch = []
        total = 0
        while todo and total < 25000000:
            v = todo.pop()
            total += size[v]
            batch.append(v)
        raw = git(repo, "cat-file", "--batch", data=("\n".join(batch) + "\n").encode())
        start = 0
        for oid in batch:
            mid = raw.index(b"\n", start)
            assert raw[start:mid].decode() == f"{oid} blob {size[oid]}"
            end = mid + 1 + size[oid]
            assert raw[end : end + 1] == b"\n"
            content[oid] = raw[mid + 1 : end]
            start = end + 1
        assert start == len(raw)
    return size, content


def coded(buf):
    if b"\0" in buf:
        return "binary"
    try:
        buf.decode()
    except UnicodeDecodeError:
        return "encoding"
    return "ok"


def records(buf):
    parts = buf.split(b"\n")
    return [v + b"\n" for v in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def choose(stem, first, after, last):
    a, b = records(first), records(after)
    ca, cb = Counter(a), Counter(b)
    loc = {v: n for n, v in enumerate(b, 1) if cb[v] == 1}
    shared = [
        (i, loc[v], v)
        for i, v in enumerate(a, 1)
        if ca[v] == 1
        and v in loc
        and len(v) <= 300
        and len(b"".join(v.split())) >= 16
        and any(c.isalpha() for c in v.decode())
    ]

    def rank(entry):
        return sha(stem + str(entry[0]))

    first_choice = min(shared, key=rank, default=None)
    c = records(last)
    cc = Counter(c)
    exposed = [k for k in shared if not cc[k[2]]]
    at_risk = min(exposed, key=rank, default=None)

    def site(v):
        if v is None:
            return None
        n, m, raw = v
        return dict(start=n, at=m, digest=hashlib.sha256(raw).hexdigest(), later=cc[raw])

    # All eligible numbers allow an offline check of both hash draws.
    return dict(
        lengths=[len(a), len(b), len(c)],
        eligible=[x[0] for x in shared],
        absent=[x[0] for x in exposed],
        early=site(first_choice),
        risk=site(at_risk),
    )


def extract(repo, inv):
    name = inv["project"]
    events = inv["events"]
    revs = [t[0] for t in events]
    moves, warnings = discover(repo, events)
    selected = [m for m in moves if YEAR_START <= events[m[0]][1] < YEAR_STOP]
    names = sorted({s for m in selected for s in m[1:3]})
    address = {p: i for i, p in enumerate(names)}
    all_moves = {(m[0], m[1]): m[2] for m in moves}
    assert len(all_moves) == len(moves)
    earliest = min([m[0] for m in selected], default=len(revs))
    touch = defaultdict(list)
    if selected:
        for i, edits in walk(repo, revs, len(revs) - 1):
            if i < earliest:
                break
            for path in edits.keys() & address.keys():
                old, new, left, right = edits[path]
                touch[path].append((i, old, left, new, right, all_moves.get((i, path), "")))
    paths = [list(reversed(touch[p])) for p in names]
    index = {(p, row[0]): j for p, h in zip(names, paths, strict=True) for j, row in enumerate(h)}
    cases = []
    objects = set()
    for i, src, dst, old, lo, new, hi, score in selected:
        a, b = address[src], address[dst]
        u, v = index[src, i], index[dst, i]
        assert paths[a][u][1:4] == (old, lo, "000000") and paths[a][u][5] == dst
        assert paths[b][v][1] == "000000" and paths[b][v][3:5] == (new, hi)
        later = paths[b][v + 1] if v + 1 < len(paths[b]) else None
        back = paths[a][u + 1][0] if u + 1 < len(paths[a]) else None
        follow = later[0] if later else None
        fate = "untouched"
        if later:
            j, mode, prev, change, nxt, where = later
            assert mode == new and prev == hi
            fate = (
                "move"
                if where
                else "delete"
                if change == "000000"
                else "edit"
                if change in FILE and hi != nxt
                else "other"
            )
        row = dict(
            pos=i,
            src=a,
            dst=b,
            similarity=score,
            reuse=back,
            next=follow,
            fate=fate,
            production=bool(production(src) and production(dst)),
        )
        cases.append(row)
        if (
            not row["production"]
            or fate not in ("edit", "delete")
            or old not in FILE
            or new not in FILE
        ):
            continue
        targets = [(src, old, lo), (dst, new, hi)]
        if fate == "edit":
            targets.append((dst, later[3], later[4]))
        row["versions"] = targets
        objects.update(t[2] for t in targets)
    measures, content = blobs(repo, objects)
    for row in cases:
        if "versions" not in row:
            continue
        targets = row.pop("versions")
        row["sizes"] = [measures[t[2]] for t in targets]

        def reason():
            for path, mode, obj in targets:
                if limit(path, [mode, obj, 0], [mode, obj, 0]) == "name":
                    return "name"
                if measures[obj] > MAX:
                    return "size"
                status = coded(content[obj])
                if status != "ok":
                    return status
            return "ok"

        row["read"] = reason()
        if row["read"] == "ok":
            stem = "|".join(
                ["place", name, revs[row["pos"]], names[row["src"]], names[row["dst"]], ""]
            )
            r = [content[t[2]] for t in targets]
            row.update(choose(stem, r[0], r[1], r[2] if len(r) == 3 else b""))
    return dict(
        project=name, tip=revs[-1], warning=warnings, names=names, history=paths, moves=cases
    )


def main(root):
    folder = root / "moves" / "frame"
    folder.mkdir(exist_ok=True, parents=True)
    pool = {n: p for n, p, _ in repositories(RAW)}
    result = []
    for n, inv in enumerate(histories(), 1):
        project = inv["project"]
        f = folder / (project.replace("/", "__") + ".json")
        if not f.exists():
            write(f, extract(pool[project], inv))
        data = get(f)
        assert data["project"] == project and data["tip"] == inv["tip"]
        result.append(data)
        print(
            n,
            project,
            len(data["moves"]),
            sum(bool(r.get("early")) for r in data["moves"]),
            flush=True,
        )
    assert len(result) == 78
    lines(PAPER / "moves-frame.jsonl", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", required=True, type=Path)
    main(p.parse_args().root.resolve())
