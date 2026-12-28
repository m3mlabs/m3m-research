"""Admit only text whose last known public form predates the relevant merge."""

import argparse
import json
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

from field_lab.history import digest, show
from native_lab.bundle import require

from .frame import emit, read


def load(root, kind, project, num):
    return json.loads((root / f"{kind}-{project}-{num}.json").read_text())


def references(repo, text):
    local = re.findall(r"(?<![\w/])#(\d{3,5})\b", text)
    full = re.findall(r"github\.com/" + re.escape(repo) + r"/(?:issues|pull)/(\d+)", text, re.I)
    return {int(x) for x in local + full}


def stamp(value):
    return datetime.fromisoformat(value)


def dated(entry, created, edited, cutoff):
    if not entry["body"].strip():
        return "blank"
    if entry["bot"]:
        return "bot"
    if not created:
        return "unknown"
    if stamp(created) > stamp(cutoff):
        return "late"
    if edited and stamp(edited) > stamp(cutoff):
        return "revised"
    if entry["kind"] == "comment" and not edited:
        return "unknown"
    return "in"


def by_id(items):
    return {d["databaseId"]: d for d in items}


def entries(root, r, num, cutoff):
    proj = r["project"]
    d = load(root, "origin", proj, num)
    info = load(root, "date", proj, num)
    first = num == r["pr"]
    require(info["number"] == d["number"] == num and d["repo"] == r["repo"], "Misfiled source")
    if first:
        require(info["mergeCommit"]["oid"] == r["commit"] and info["mergedAt"] == cutoff, "Different PR")
    counts = Counter(e["kind"] for e in d["entries"])
    require(counts["description"] == 1 and counts["comment"] == d["count"], "Missing comments")
    reviews = info.get("reviews", {})
    require(not reviews.get("pageInfo", {}).get("hasNextPage"), "Incomplete review timeline")
    rev = by_id(reviews.get("nodes", []))
    inline = by_id(load(root, "inline", proj, num)) if counts["inline"] else {}
    require(counts["review"] == len(rev) and counts["inline"] == len(inline), "Incomplete reviews")
    seen = set()
    for e in d["entries"]:
        kind = e["kind"]
        url = e["url"]
        require(url.split("#")[0] == info["url"] and url not in seen, "Unverified URL")
        seen.add(url)
        if kind == "description":
            created, edited = info["createdAt"], info["lastEditedAt"]
        elif kind == "comment":
            created, edited = e["created"], e["updated"]
        elif kind == "review":
            item = rev[int(url.split("pullrequestreview-")[1])]
            created, edited = item["submittedAt"], item["lastEditedAt"]
        else:
            require(kind == "inline", "Unknown type")
            item = inline[int(url.split("discussion_r")[1])]
            dates = [item["publishedAt"], (item.get("pullRequestReview") or {}).get("submittedAt")]
            created = max(dates, key=stamp) if all(dates) else None
            edited = item["lastEditedAt"]
        yield dict(
            url=url,
            kind=kind,
            path=e["path"],
            created=created,
            edited=edited,
            body=e["body"],
            sha256=digest(e["body"].encode()),
            source="primary" if first else "linked",
            status=dated(e, created, edited, cutoff),
        )


def record(source, root, r):
    proj, num = r["project"], r["pr"]
    cutoff = load(root, "date", proj, num)["mergedAt"]
    message = show(source / (proj + ".git"), "show", "-s", "--format=%B", r["commit"])
    sources = list(entries(root, r, num, cutoff))
    docs = [message] + [s["body"] for s in sources if s["status"] == "in"]
    linked = sorted(set.union(*(references(r["repo"], txt) for txt in docs)) - {num})
    for n in linked:
        sources.extend(entries(root, r, n, cutoff))
    return dict(
        case=r["case"],
        cutoff=cutoff,
        linked=linked,
        documents=sorted(sources, key=lambda d: (d["created"] or "", d["url"])),
    )


def inventory(rows):
    counts = {}
    for key in ["primary", "linked"]:
        selected = [d for r in rows for d in r["documents"] if d["source"] == key]
        counts[key] = dict(
            Counter(d["status"] for d in selected),
            documents=len(selected),
            unique=len({d["url"] for d in selected}),
        )
    return dict(
        counts=counts,
        rows=[
            dict(r, documents=[{k: v for k, v in d.items() if k != "body"} for d in r["documents"]])
            for r in rows
        ],
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--raw", required=True, type=Path)
    p.add_argument("--local", type=Path)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    data = [record(a.source, a.raw, r) for r in read("frame")["rows"]]
    if a.local:
        a.local.write_text(json.dumps(data))
    result = inventory(data)
    emit("sources", result, a.verify)
    print(result["counts"])
    print([r["case"] for r in data if not any(d["status"] == "in" for d in r["documents"])])


if __name__ == "__main__":
    main()
