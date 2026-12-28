"""Identify the remaining opening-code citations with the same archived material."""

import json

from field_lab.history import git
from replay_lab.opening import assignments
from replay_lab.sources import RAW, repositories
from replay_lab.timeline import load
from review.distance import FILE, SOURCE, P, docket, key, read

from .distance import HOMES, document, sha
from .score import lines

ARCHIVES = {
    **{SOURCE[k]: home for k, home in HOMES.items()},
    "issue-screen": "issue-docs",
    "alerts": "alert-docs",
    "file-control": "control-docs",
}


def reconstruct(row, job, repo):
    rev = row["checkout"]
    assert rev == job["base"] and row["id"] == job["id"]
    origin = row["reading"]
    n = int(row["number"])
    raw = (P.parent.parent / ARCHIVES[origin] / f"{n:03d}.json").read_bytes()
    assert sha(raw) == row["sha256"]
    source = json.loads(raw)
    assert source["checkout"] == rev and key(row) == key(source)
    body = source["documents"]["B"]
    names = set(git(repo, "ls-tree", "-rz", "--name-only", rev).decode().split("\0"))
    mapped = {}
    offset = 0
    for name in sorted(names & set(job["paths"] + job["test_paths"])):
        data = git(repo, "show", rev + ":" + name)
        if b"\x00" in data:
            continue
        assert body[offset] == "FILE " + name
        offset += 1
        for line, index in document(data):
            assert line == body[offset]
            offset += 1
            mapped[offset] = name, index
    assert offset == len(body)
    cites = []
    for ref in docket(row):
        j = int(ref[1:])
        name, index = mapped[j]
        archived = git(repo, "cat-file", "blob", rev + ":" + name)
        exact = archived.split(b"\n")[index - 1].rstrip(b"\r")
        assert index > 0 and exact.strip() and exact == body[j - 1].encode()
        cites.append(
            dict(
                ref=ref,
                line=index,
                path=name,
                sha=sha(archived),
                text=sha(exact),
                test=int(name in job["test_paths"]),
            )
        )
    assert cites
    return dict(
        id=job["id"],
        earlier=row["earlier"],
        dossier=row["sha256"],
        origin=origin,
        number=n,
        revision=rev,
        citations=cites,
    )


def main():
    old = {key(r) for r in read(P / FILE)}
    need = [
        r
        for r in read(P / "inventory.csv")
        if int(r["calendar"])
        and r["support"] == "code"
        and r["assessment"] in ("preserve", "revise")
        and key(r) not in old
    ]
    assert len(need) == 75 and len(old) == 334
    jobs = {r["id"]: r for r in assignments(RAW, load(RAW))}
    projects = {name: repo for name, repo, _ in repositories(RAW)}
    exact = []
    for r in sorted(need, key=key):
        a = jobs[r["id"]]
        exact.append(reconstruct(r, a, projects[a["repo"]]))
    lines(P / "author-citations.jsonl", exact)
    print(len(exact), "additional pairs,", sum(len(r["citations"]) for r in exact), "lines checked")


if __name__ == "__main__":
    main()
