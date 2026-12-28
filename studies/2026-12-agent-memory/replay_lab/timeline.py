"""Turn frozen PR discussions into an auditable timeline. Timestamps never replace Git ancestry."""

import argparse
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

from field_lab.history import digest

from .catalog import catalog, encode, parquet_rows, timestamp
from .discussions import get, links, requests
from .sources import RAW

DAY = 86400


def compact(text):
    return " ".join((text or "").split())


def issue_identity(pr, issues, prompt):
    """Only use a whole issue body that demonstrably occurred in the task text before the PR opened."""
    when = timestamp(pr["createdAt"])
    hits = []
    unknown = False
    for item in issues:
        if not item or not compact(item.get("body")):
            continue
        if compact(item["body"]) not in compact(prompt):
            continue
        if timestamp(item["createdAt"]) >= when or (
            item["lastEditedAt"] and timestamp(item["lastEditedAt"]) >= when
        ):
            unknown = True
            continue
        hits.append(item)
    if not hits:
        return "edited_or_late" if unknown else "unmatched", None
    if len(hits) > 1:
        return "ambiguous_issue", None
    item = hits[0]
    if (item.get("author") or {}).get("__typename") != "User":
        return "unknown_author_or_bot", None
    number = pr["number"]
    if re.search(rf"(?im)^diff --git |^@@ -\d|(?:/pull/|#){number}\b", item["body"]):
        return "inspect_request", None
    return "dated", item


def incomplete(row):
    fields = ("reviews", "comments", "closingIssuesReferences")
    return any(k in row and row[k]["totalCount"] != len(row[k]["nodes"]) for k in fields)


def documents(item, kind):
    """Yield public document versions. Inline drafts become usable only at review submission."""

    def doc(obj, role, field="createdAt", released=None):
        created = obj[field]
        if (
            not created
            or not compact(obj["body"])
            or (obj.get("author") or {}).get("__typename") != "User"
        ):
            return
        date = max(timestamp(d) for d in [created, obj["lastEditedAt"], released] if d)
        event = dict(
            kind=role, url=obj["url"], at=date, body=obj["body"], sha=digest(obj["body"].encode())
        )
        if role == "inline" and obj.get("path"):
            event["path"] = obj["path"]
        yield event

    yield from doc(item, kind)
    for c in item["comments"]["nodes"]:
        yield from doc(c, kind + "_comment")
    for r in item.get("reviews", {}).get("nodes", []):
        if not r["submittedAt"]:
            continue
        yield from doc(r, "review", "submittedAt")
        for c in r["comments"]["nodes"]:
            yield from doc(c, "inline", "publishedAt", r["submittedAt"])


def title_at(info, cut):
    """Undo later renames. Fail closed on incomplete or inconsistent history."""
    if not info:
        return None
    changes = info["timelineItems"]
    nodes = changes["nodes"]
    if not compact(info["title"]) or changes["totalCount"] != len(nodes) or any(not row for row in nodes):
        return None
    title = info["title"]
    last = float("inf")
    then = title
    for edit in reversed(nodes):
        at = timestamp(edit["createdAt"])
        if title != edit["currentTitle"] or at > last or at < timestamp(info["createdAt"]):
            return None
        last = at
        title = edit["previousTitle"]
        if at >= cut:
            then = title
    return then


def source(raw, r, prompt):
    number = int(r["id"].rsplit("-", 1)[1])
    folder = raw / "discussions" / r["repo"].replace("/", "__")
    receipt = get(folder, "pullRequest", number)
    pr = receipt["item"]
    if not pr or not pr["mergedAt"] or (pr["mergeCommit"] or {}).get("oid") != r["landing"]:
        return dict(request_status="unconfirmed_merge"), []
    if (
        receipt["requested"] != r["repo"]
        or pr["number"] != number
        or timestamp(pr["createdAt"]) != r["created"]
        or timestamp(pr["mergedAt"]) <= max(r["created"], r["base_time"])
    ):
        return dict(request_status="pr_mismatch"), []
    refs = links(receipt["canonical"], pr)
    issues = []
    for n in sorted(refs):
        d = get(folder, "issue", n)
        if d["requested"] != r["repo"] or d["canonical"] != receipt["canonical"] or d["number"] != n:
            raise ValueError("Bad source identity")
        issues.append(d["item"])
    status, issue = issue_identity(pr, issues, prompt)
    events = list(documents(pr, "pr"))
    partial = incomplete(pr) or any(incomplete(rev) for rev in pr["reviews"]["nodes"])
    data = dict(
        request_status=status,
        available=max(timestamp(pr["mergedAt"]), r["landed"]),
        canonical=receipt["canonical"],
        pr=pr["url"],
    )
    if issue:
        info = get(folder, "title", issue["number"])["item"]
        title = title_at(info, r["created"])
        if not title or info["url"] != issue["url"] or info["createdAt"] != issue["createdAt"]:
            data["request_status"] = "unknown_title"
            issue = None
        elif re.search(rf"(?:/pull/|#){number}\b", title):
            data["request_status"] = "inspect_request"
            issue = None
    if issue:
        data.update(
            title_hash=digest(title.encode()),
            renamed=bool(info["timelineItems"]["nodes"]),
            restored=title != info["title"],
            title_in_task=compact(title) in compact(prompt),
        )
        data.update(
            issue=issue["url"],
            issue_created=timestamp(issue["createdAt"]),
            body=digest(issue["body"].encode()),
        )
        for event in documents(issue, "issue"):
            if event["kind"] == "issue":
                event["title"] = title
            events.append(event)
        partial = partial or incomplete(issue)
    if len({e["url"] for e in events}) != len(events):
        raise ValueError("Duplicate discussion event")
    return dict(data, partial=partial), sorted(events, key=lambda e: (e["at"], e["url"]))


def eligible(previous, current):
    """The entire previous fix predates both the new request's PR and the checkout."""
    return (
        "available" in previous
        and "pr" in current
        and previous["id"] != current["id"]
        and previous["repo"] == current["repo"]
        and previous["canonical"] == current["canonical"]
        and previous["landing"] != current["landing"]
        and previous["end"] <= current["start"]
        and previous["available"] < current["created"]
        and previous["available"] <= current["base_time"]
        and (not previous.get("issue") or previous["issue"] != current.get("issue"))
    )


def visible(records, current):
    return sorted((p for p in records if eligible(p, current)), key=lambda p: (p["end"], p["id"]))


def dated(records):
    return [r for r in records if r["request_status"] == "dated"]


def load(raw):
    return [json.loads(x) for x in (raw / "timeline.jsonl").read_text().splitlines()]


def dimension(records):
    groups = defaultdict(set)
    for r in dated(records):
        groups[r["issue"]].add(r["id"])
    for r in dated(records):
        if len(groups[r["issue"]]) != 1:
            r["request_status"] = "reused_issue"
    return dict(
        requests=Counter(r["request_status"] for r in records),
        confirmed=sum("pr" in r for r in records),
        partial=sum(r.get("partial", False) for r in records),
        dated_projects=len({r["repo"] for r in dated(records)}),
    )


def build(raw):
    known = catalog(raw)
    projects = requests(raw)
    wanted = {name.replace("/", "__") + "-" + str(i) for name, nums in projects.items() for i in nums}
    prompts = {
        r["instance_id"].lower(): r["problem_statement"]
        for s, p, i, r in parquet_rows(raw, select=wanted)
        if known[r["instance_id"].lower()]["origin"] == [s, p, i]
    }
    if prompts.keys() != wanted:
        raise ValueError("Some requests are missing")
    records = []
    folder = raw / "events"
    folder.mkdir(exist_ok=True)
    for name in projects:
        slug = name.replace("/", "__")
        docs = {}
        for result in map(json.loads, (raw / "landings" / (slug + ".jsonl")).read_text().splitlines()):
            if result["status"] != "verified":
                continue
            key = result["id"]
            c = known[key]
            if c["flags"] or digest(prompts[key].encode()) != c["request"]:
                raise ValueError("Unapproved task")
            row = {
                **result,
                **{k: c[k] for k in ("repo", "base", "created", "language")},
                "trace": bool(c["trace"]),
            }
            data, events = source(raw, row, prompts[key])
            docs[key] = events
            records.append(dict(row, **data))
        (folder / (slug + ".json")).write_text(encode(docs) + "\n")
    report = dimension(records)
    records.sort(key=lambda r: (r["repo"], r["end"], r["id"]))
    if len(records) != len(wanted) or len(set(r["landing"] for r in records)) != len(records):
        raise ValueError("Duplicated or missing landing")
    (raw / "timeline.jsonl").write_text("".join(encode(r) + "\n" for r in records))
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    print(encode(build(parser.parse_args().raw)))
