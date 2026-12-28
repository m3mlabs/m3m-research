"""Prepare safe production addresses from the actual Git tree for each history prefix."""

import argparse
import hashlib
import io
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.citation_history import MAX_BLOB, MAX_PATHS, production
from review.neighbor_plan import jobs, timeline, validate
from review.verify import PAPER

from .citation_history import sizes, walk
from .collect import write
from .endpoint import enclose
from .other_files import mode
from .packets import tag
from .projected import admissible
from .projected_review import bytes_for
from .routes import windows
from .score import get, lines


def identity(k):
    return hashlib.sha256(k.encode("utf-8", errors="surrogateescape")).hexdigest()


def checked(mirror, revs, d):
    codes = {k: i for i, k in enumerate(d["paths"])}
    index = {}
    operations = [None] * len(revs)
    for i, changes in walk(mirror, revs, len(revs) - 1, decode_errors="surrogateescape"):
        patch = {}
        for path, (a, b, lo, hi) in changes.items():
            p = codes[identity(path)]
            assert index.setdefault(p, path) == path
            patch[p] = (mode(a), mode(b), lo, hi)
            assert bool(d["tags"][p] & 1) == production(path)
        assert sorted(25 * p + 5 * a + b for p, (a, b, lo, hi) in patch.items()) == d["changes"][i]
        operations[i] = patch
    assert len(codes) == len(index) and None not in operations
    return index, operations


def probe(mirror, names, state, paths):
    rows = []
    todo = {}
    text = {}
    for p in paths:
        item = dict(p=p)
        if not production(names[p]):
            why = "other"
        elif p not in state:
            why = "absent"
        elif state[p][0] not in (1, 2):
            why = "special"
        elif not admissible(names[p]):
            why = "name"
        else:
            item["oid"] = state[p][1]
            todo[p] = item["oid"]
            why = "ok"
        rows.append(dict(item, why=why))
    lengths = sizes(mirror, set(todo.values()))
    raw = dict(bytes_for(mirror, [h for h, n in lengths.items() if n <= MAX_BLOB]))
    for row in rows:
        p = row["p"]
        if p not in todo:
            continue
        oid = todo[p]
        row["size"] = lengths[oid]
        if lengths[oid] > MAX_BLOB:
            row["why"] = "size"
        elif b"\0" in raw[oid]:
            row["why"] = "binary"
        else:
            try:
                body = raw[oid].decode("utf-8")
            except UnicodeDecodeError:
                row["why"] = "encoding"
                continue
            assert len(body.encode("utf-8")) == lengths[oid]
            row["text"] = tag(body)
            text[p] = body
    return rows, text


def spans(mirror, names, task, supplied):
    ids = {names[p]: p for p in supplied}
    blocks = windows(mirror, dict(paths=list(ids), landing=task["rev"])) if task["i"] else []
    proposals = [[ids[name], a, b] for name, a, b in blocks[:8]]
    backup = []
    for p, a, b in proposals:
        view = io.StringIO(supplied[p], newline=None).read().split("\n")
        span = enclose(view, a, b)
        if span and [p, *span] not in backup:
            backup.append([p, *span])
    return dict(blocks=len(blocks), spans=proposals, fallback=backup)


def prepare(mirror, job):
    h, d, reads, _, _ = job
    revs = [event[0] for event in h["events"]]
    names, operations = checked(mirror, revs, d)
    pending = {x["i"]: x for x in timeline(*job)}
    state = {}
    output = []
    kept = {}
    for i, patch in enumerate(operations):
        if not pending:
            break
        event = i in pending
        if event:
            task = pending.pop(i)
            relevant = sorted((p for p in patch if production(names[p])), key=names.get)[:MAX_PATHS]
            row = dict(task=task, production=relevant)
            if i in reads:
                for alias, query in (("query", relevant), ("extra", task["neighbors"])):
                    row[alias], text = probe(mirror, names, state, query)
                    kept.update({str(p): names[p] for p in text})
        for p, (a, b, lo, hi) in patch.items():
            assert state.get(p, (0, "0" * 40)) == (a, lo)
            if b:
                state[p] = (b, hi)
            else:
                del state[p]
        if event:
            if "save" in task:
                row["source"], text = probe(mirror, names, state, relevant)
                row.update(spans(mirror, names, task, text))
                kept.update({str(p): names[p] for p in text})
            output.append(row)
    assert not pending
    return dict(project=d["project"], tip=d["tip"], rows=output), kept


def folder(base, name):
    return base / "neighborhood" / name.replace("/", "__")


def plan(base):
    mirrors = {p: r.resolve() for p, r, t in repositories(RAW)}
    results = []
    for n, job in enumerate(jobs(), 1):
        k = job[0]["project"]
        dest = folder(base, k)
        dest.mkdir(exist_ok=True, parents=True)
        path = dest / "inputs.json"
        if not path.exists():
            d, names = prepare(mirrors[k], job)
            write(path, dict(plan=d, names=names))
        value = get(path)
        for p, name in value["names"].items():
            assert admissible(name) and identity(name) == job[1]["paths"][int(p)]
        validate(value["plan"], job)
        results.append(value["plan"])
        print(n, "projects of 45 checked", flush=True)
    lines(PAPER / "neighbor-plan.jsonl", results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    plan(p.parse_args().root.resolve())
