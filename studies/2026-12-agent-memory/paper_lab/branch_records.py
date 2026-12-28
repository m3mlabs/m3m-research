"""Add read-only metadata from a matched public pull request, plus branch messages.

Use --fetch for missing responses only. All discussion text stays in the private
research directory. Offline replay reads those responses without going online.
"""

import argparse
import json
import os
import subprocess
from pathlib import Path

from field_lab.history import git, show
from replay_lab.catalog import timestamp
from replay_lab.discussions import get, links, more, request, unchanged, write_public
from replay_lab.sources import FULL_NAME, RAW, SHA, repositories
from replay_lab.timeline import documents, incomplete
from review.other_claims import P, frame, sha
from review.portfolios import read

from .other_witnesses import scrub
from .score import lines

RESERVE = 3500
# Same public repository and frozen SHA. The panel retains its earlier name.
RENAMED = {
    "joshuakgoldberg/template-typescript-node-package": "joshuakgoldberg/create-typescript-app"
}


def study():
    cases, _, hs = frame()
    outputs = read(P / "channel-choices.csv")
    for x, record in zip(cases, outputs, strict=True):
        assert x["n"] == int(record["n"]) and x["landing"] == record["landing"]
        if record["main"] == "1":
            x["numbers"] = hs[x["project"]]["events"][x["position"]][2]
            yield x


def check(budget):
    if budget["remaining"] < RESERVE:
        raise RuntimeError("Preserve GitHub query reserve")


def related(project, rev):
    assert FULL_NAME.fullmatch(project) and SHA.fullmatch(rev)
    owner, name = project.split("/")
    query = (
        'query {rateLimit{remaining cost} repository(owner:"' + owner + '", name:"' + name + '"){'
        'isPrivate nameWithOwner object(oid:"' + rev + '"){ ... on Commit { oid '
        "associatedPullRequests(first:20){totalCount nodes {number repository{isPrivate nameWithOwner} "
        "mergedAt mergeCommit{oid}}}}}}}"
    )
    p = subprocess.run(
        ["gh", "api", "graphql", "--hostname", "github.com", "-f", "query=" + query],
        capture_output=True,
        timeout=120,
        env={**os.environ, "GH_PROMPT_DISABLED": "1"},
    )
    if p.returncode:
        raise RuntimeError((project, rev, p.stderr[:220]))
    result = json.loads(p.stdout)
    assert not result.get("errors")
    data = result["data"]
    check(data["rateLimit"])
    r = data["repository"]
    assert r["isPrivate"] is False and r["nameWithOwner"].lower() == project
    if r["object"] is None:
        return dict(total=None, matches=[])
    assert r["object"]["oid"] == rev
    pulls = r["object"]["associatedPullRequests"]
    return dict(
        total=pulls["totalCount"],
        matches=[
            dict(
                number=p["number"], merge=(p["mergeCommit"] or {}).get("oid"), merged=p["mergedAt"]
            )
            for p in pulls["nodes"]
            if p["repository"]["isPrivate"] is False
            and p["repository"]["nameWithOwner"].lower() == project
        ],
    )


def hosted(folder, project, kind, number, fetch):
    path = folder / f"{kind}-{number}.json"
    if not path.exists() and fetch:
        repo, budget = request(project, kind, [number])
        check(budget)
        value = repo[f"n{number}"]
        if value and more(value):
            repo, budget = request(project, kind, [number], {number: value})
            check(budget)
            if not unchanged(value, repo[f"n{number}"]):
                raise RuntimeError("Discussion changed during collection")
        write_public(folder, project, kind, [number], repo)
    doc = get(folder, kind, number)
    assert doc["requested"] == project == doc["canonical"] and doc["number"] == number
    return doc["item"]


def pull(folder, x, fetch):
    project, rev = RENAMED.get(x["project"], x["project"]), x["landing"]
    address = folder / "links.json"
    if not address.exists() and fetch:
        address.write_text(json.dumps(related(project, rev)) + "\n")
    info = json.loads(address.read_text())
    numbers = set(x["numbers"]) | {a["number"] for a in info["matches"]}
    info.update(candidates=[], matched=[], issues=[])
    bodies = {}
    for n in sorted(numbers):
        pr = hosted(folder, project, "pullRequest", n, fetch)
        landing = ((pr or {}).get("mergeCommit") or {}).get("oid")
        merged = timestamp(pr["mergedAt"]) if pr and pr["mergedAt"] else None
        info["candidates"].append(dict(number=n, merge=landing, at=merged))
        if landing != rev or not merged:
            continue
        partial = incomplete(pr) or any(incomplete(r) for r in pr["reviews"]["nodes"])
        info["matched"].append(dict(number=n, at=merged, partial=partial))
        for e in documents(pr, "pr"):
            bodies[e["url"]] = e
        for i in sorted(links(project, pr)):
            issue = hosted(folder, project, "issue", i, fetch)
            info["issues"].append(
                dict(pr=n, number=i, found=bool(issue), partial=bool(issue) and incomplete(issue))
            )
            if issue:
                for e in documents(issue, "issue"):
                    assert bodies.setdefault(e["url"], e) == e
    return info, sorted(bodies.values(), key=lambda e: (e["at"], e["url"]))


def supplemental(repo, x):
    rev = x["landing"]
    parents = show(repo, "show", "-s", "--format=%P", rev).split()
    assert parents[0] == x["parent"]
    if len(parents) == 1:
        return parents, []
    raw = git(
        repo,
        "-c",
        "log.showSignature=false",
        "log",
        "-z",
        "--no-notes",
        "--no-decorate",
        "--topo-order",
        "--reverse",
        "--format=format:%H%x00%ct%x00%B",
        *parents[1:],
        "^" + parents[0],
        "--",
    )
    if not raw:
        return parents, []
    p = raw.split(b"\0")
    assert len(p) % 3 == 0
    events = []
    for j in range(0, len(p), 3):
        url = "https://github.com/" + x["project"] + "/commit/" + p[j].decode()
        text = p[j + 2].decode("utf8", "replace")
        events.append(dict(kind="branch", url=url, at=int(p[j + 1]), sha=sha(text), body=text))
    assert len(events) == len({r["url"] for r in events})
    return parents, events


def run(root, fetch, only):
    db = root / "questions/channels/supplement"
    repos = {k: r for k, r, _ in repositories(RAW)}
    records = []
    for x in study():
        if only and x["n"] not in only:
            continue
        folder = db / str(x["n"])
        folder.mkdir(exist_ok=True, parents=True, mode=0o700)
        parents, events = supplemental(repos[x["project"]], x)
        extra = {}
        cut = x["cut"]
        if x["source"] == "git":
            extra, new = pull(folder, x, fetch)
            cut = max([cut] + [m["at"] for m in extra["matched"]])
            events.extend(new)
        listing = []
        view = {}
        for e in events:
            assert e["url"] != x["url"] and e["sha"] == sha(e["body"])
            t = e["at"]
            allowed = t <= (x["cut"] if e["kind"] == "branch" else cut)
            key = "u" + str(len(listing) + 1)
            text = scrub(e["body"])
            listing.append(
                dict(
                    key=key,
                    url=e["url"],
                    kind=e["kind"],
                    at=t,
                    digest=e["sha"],
                    shown=sha(text),
                    lines=len(text.split("\n")),
                    chars=len(text),
                    allowed=allowed,
                )
            )
            if allowed:
                view[key] = text
        item = dict(
            n=x["n"],
            project=x["project"],
            landing=x["landing"],
            parents=parents,
            cut=x["cut"],
            extra=extra,
            extended=cut,
            events=listing,
        )
        lines(folder / "display.jsonl", [item, view])
        records.append(item)
        print(
            x["n"],
            len(parents),
            len(extra.get("matched", [])),
            len(events),
            len(view),
            sum(map(len, view.values())),
            flush=True,
        )
    if not only:
        assert len(records) == 55
        lines(P / "channel-supplement.jsonl", records)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--only", type=int, nargs="+")
    a = p.parse_args()
    run(a.root, a.fetch, a.only)
