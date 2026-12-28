"""Construct a redacted merge supplement from only the newly reachable messages."""

import argparse
from collections import defaultdict
from pathlib import Path

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER, sha
from review.lasting import complete
from review.verify import records

from .backrefs import visible
from .score import get, lines

WORK = Path("../backrefs/supplement")


def bundle(repo, h, parents, source):
    args = [
        "-c",
        "log.showSignature=false",
        "log",
        "-z",
        "--no-decorate",
        "--no-notes",
        "--format=format:%H%x00%ct%x00%B",
    ]
    if len(parents) > 1:
        args += ["--reverse", "--topo-order", parents[0] + ".." + h]
    else:
        args += ["-1", h]
    raw = git(repo, *args).split(b"\0")
    assert len(raw) % 3 == 0 and raw[-3].decode() == h
    rows = []
    body = []
    order = [len(raw) - 3, *range(0, len(raw) - 3, 3)]
    for i in order:
        text = raw[i + 2].decode("utf-8", "replace").replace("\r", "")
        s = visible(text)
        if body:
            body.append("")
        first = len(body) + 1
        body.extend(s.split("\n"))
        rows.append(
            dict(
                head=raw[i].decode(),
                date=int(raw[i + 1]),
                message=sha(text),
                redacted=sha(s),
                first=first,
                last=len(body),
                size=len(s),
            )
        )
    assert rows[0]["message"] == source
    msg = "\n".join(body)
    assert len({t["head"] for t in rows}) == len(rows)
    return dict(head=h, nodes=rows, sha=sha(msg), size=len(msg)), msg


def collect():
    pairs = complete()
    lookup = defaultdict(dict)
    branches = {}
    for r in pairs:
        for k, body in (("earlier", "old_body"), ("later", "new_body")):
            assert lookup[r["project"]].setdefault(r[k], r[body]) == r[body]
    material = []
    forks = []
    for name, repo, _tip in repositories(RAW):
        if name not in lookup:
            continue
        wanted = lookup[name]
        text = git(
            repo,
            "log",
            "--no-walk",
            "--format=%H %P",
            "--stdin",
            data=("\n".join(sorted(wanted)) + "\n").encode(),
        )
        history = {t.split()[0]: t.split()[1:] for t in text.decode().splitlines()}
        assert history.keys() == wanted.keys()
        for key, ids in sorted(history.items()):
            forks.append(dict(project=name, head=key, parents=ids))
        batch = [
            r
            for r in pairs
            if r["project"] == name
            and max(len(history[r["earlier"]]), len(history[r["later"]])) > 1
        ]
        for key in sorted({r[k] for r in batch for k in ("earlier", "later")}):
            stamp, doc = bundle(repo, key, history[key], wanted[key])
            material.append(dict(project=name, **stamp))
            branches[key] = doc
    print(
        len(pairs),
        len(forks),
        len(material),
        sum(len(r["nodes"]) - 1 for r in material),
        max(t["size"] for t in material),
    )
    lines(WORK / "texts.jsonl", [branches])
    lines(PAPER / "secondary-parents.jsonl", forks)
    lines(PAPER / "secondary-branches.jsonl", material)


def display(stage, start, n, size, offset):
    from review.secondary import plan, supplement

    data = get(WORK / "texts.jsonl")
    if stage == "behind":
        found = plan()[1]
        selections = [(v, "") for v in found]
    else:
        edits, wanted = supplement()
        selections = [(r["later"], r["selected"]) for r in wanted]
    ix = {r["head"]: r for r in records("secondary-branches")}
    for i, (h, hint) in enumerate(selections, 1):
        if not start <= i < start + n:
            continue
        text = data[h]
        assert sha(text) == ix[h]["sha"]
        print("\n", i, hint)
        for j, t in enumerate(text.split("\n"), 1):
            if t.strip() and offset <= j and j - offset <= size and size > 0:
                print(j, t.strip())
        if j - offset > size:
            print("... ends", j)


if __name__ == "__main__":
    q = argparse.ArgumentParser(description=__doc__)
    q.add_argument("stage", choices=["collect", "behind", "beside"])
    q.add_argument("start", nargs="?", type=int, default=1)
    q.add_argument("n", nargs="?", type=int, default=5)
    q.add_argument("size", nargs="?", type=int, default=400)
    q.add_argument("offset", nargs="?", type=int, default=1)
    a = q.parse_args()
    if a.stage == "collect":
        collect()
    else:
        display(a.stage, a.start, a.n, a.size, a.offset)
