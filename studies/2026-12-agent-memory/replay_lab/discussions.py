"""Collect dated public text in batches. No cross-project issue bodies or private source inputs."""

import argparse
import json
import os
import re
import subprocess
import time
from collections import defaultdict
from itertools import batched
from pathlib import Path

from .catalog import encode
from .sources import FULL_NAME, HERE, RAW

# Names and accounts are unnecessary. Keep public provenance, edit times and bot type.
COMMENT = "url createdAt lastEditedAt body author{__typename}"
COMMENTS = "comments(first:20){ totalCount nodes{" + COMMENT + "} }"
REVIEW = """
reviews(first:10) { totalCount nodes {
  url submittedAt lastEditedAt body author{__typename}
  comments(first:8){ totalCount nodes { url path publishedAt lastEditedAt body author{__typename} } }
}}
"""
PR = (
    """
number url body createdAt lastEditedAt closedAt mergedAt mergeCommit{oid} author{__typename}
closingIssuesReferences(first:5){ totalCount nodes{ number repository { isPrivate nameWithOwner } } }
"""
    + COMMENTS
    + REVIEW
)
ISSUE = "number " + COMMENT + " " + COMMENTS
TITLE = """number url title createdAt
timelineItems(first:100,itemTypes:[RENAMED_TITLE_EVENT]){
  totalCount nodes{ ... on RenamedTitleEvent {createdAt previousTitle currentTitle} }
}"""
NUM = re.compile(r"(?<![\w/])#([1-9]\d{0,7})\b")


def query(project, kind, numbers, expand=None):
    if not FULL_NAME.fullmatch(project) or kind not in ("issue", "title", "pullRequest"):
        raise ValueError("Unexpected repository or source")
    owner, repo = project.split("/")
    fields = {"pullRequest": PR, "issue": ISSUE, "title": TITLE}[kind]
    api_kind = "issue" if kind == "title" else kind
    items = []
    for n in numbers:
        if type(n) is not int or n <= 0:
            raise ValueError("Unexpected number")
        selection = fields
        if expand:
            size = min(100, expand[n].get("reviews", {}).get("totalCount", 0)) or 1
            selection = (
                fields.replace("first:20)", "first:100)")
                .replace("first:8)", "first:100)")
                .replace("first:10)", f"first:{size})")
            )
        items.append(f"n{n}:{api_kind}(number:{n}){{{selection}}}")
    return (
        f'query {{ rateLimit {{ remaining cost resetAt }} repository(owner:"{owner}",name:"{repo}") '
        "{ isPrivate nameWithOwner " + " ".join(items) + " } }"
    )


def request(project, kind, numbers, expand=None):
    body = query(project, kind, numbers, expand)
    for attempt in range(3):
        p = subprocess.run(
            ["gh", "api", "graphql", "--hostname", "github.com", "-f", "query=" + body],
            capture_output=True,
            timeout=150,
            env={**os.environ, "GH_PROMPT_DISABLED": "1"},
        )
        try:
            response = json.loads(p.stdout)
        except ValueError:
            if attempt == 2:
                raise RuntimeError((project, kind, p.returncode, p.stderr[:160]))
            time.sleep(3 * (attempt + 1))
            continue
        if response.get("errors"):
            issues = [e.get("type") for e in response["errors"]]
            if set(issues) != {"NOT_FOUND"}:
                raise RuntimeError((project, kind, str(response["errors"][0].get("message"))[:160]))
        data = response["data"]
        repo = data.get("repository")
        if not repo or repo["isPrivate"] is not False:
            raise RuntimeError(f"Unavailable public project {project}")
        return repo, data["rateLimit"]
    raise RuntimeError("Unreachable")


def links(project, pr):
    if not pr:
        return set()
    linked = {
        r["number"]
        for r in pr["closingIssuesReferences"]["nodes"]
        if not r["repository"]["isPrivate"]
        and r["repository"]["nameWithOwner"].lower() == project.lower()
    }
    # References are discovery leads only. Matching against the request happens offline.
    references = {int(n) for n in NUM.findall(pr["body"] or "")}
    pattern = r"github\.com/" + re.escape(project) + r"/issues/([1-9]\d{0,7})\b"
    references.update(int(n) for n in re.findall(pattern, pr["body"] or "", re.I))
    references.discard(pr["number"])
    return linked | set(sorted(references - linked)[:3])


def write_public(folder, project, kind, numbers, repo):
    if repo.get("isPrivate") is not False:
        raise ValueError("Skip private sources")
    canonical = repo["nameWithOwner"].lower()
    if not FULL_NAME.fullmatch(canonical):
        raise ValueError("Unexpected repository")
    for n in numbers:
        record = repo[f"n{n}"]
        if record:
            if record["number"] != n or not record["url"].lower().startswith(
                "https://github.com/" + canonical + "/"
            ):
                raise ValueError("Source mismatch")
            if kind == "pullRequest":
                refs = record["closingIssuesReferences"]
                refs["nodes"] = [
                    t
                    for t in refs["nodes"]
                    if not t["repository"]["isPrivate"]
                    and t["repository"]["nameWithOwner"].lower() == canonical
                ]
        doc = dict(requested=project, canonical=canonical, kind=kind, number=n, item=record)
        (folder / f"{kind}-{n}.json").write_text(encode(doc) + "\n")


def get(folder, kind, n):
    return json.loads((folder / f"{kind}-{n}.json").read_text())


def requests(raw):
    allowed = {name.lower() for name in json.loads((HERE / "mirrors.json").read_text())}
    tasks = defaultdict(set)
    for name in sorted(allowed):
        slug = name.replace("/", "__")
        for line in (raw / "landings" / (slug + ".jsonl")).read_text().splitlines():
            r = json.loads(line)
            if r["status"] == "verified":
                stem, num = r["id"].rsplit("-", 1)
                if stem != slug or not num.isdecimal():
                    raise ValueError("Unexpected PR identity")
                tasks[name].add(int(num))
    return tasks


def more(row):
    if not row:
        return False
    for key in ("comments", "reviews"):
        if key in row and len(row[key]["nodes"]) < min(100, row[key]["totalCount"]):
            return True
    return any(more(r) for r in row.get("reviews", {}).get("nodes", []))


def unchanged(first, new):
    """Accept more results only when the original fields, ordering and totals still agree."""
    if isinstance(first, dict):
        return (
            isinstance(new, dict)
            and first.keys() == new.keys()
            and all(unchanged(v, new[k]) for k, v in first.items())
        )
    if isinstance(first, list):
        return (
            isinstance(new, list)
            and len(first) <= len(new)
            and all(unchanged(x, y) for x, y in zip(first, new))
        )
    return first == new


def gather(raw, only=None, reserve=3500):
    # Each invocation resumes missing public items. A complete frozen release is never refreshed in place.
    for project, prs in requests(raw).items():
        if only and project not in only:
            continue
        folder = raw / "discussions" / project.replace("/", "__")
        folder.mkdir(parents=True, exist_ok=True, mode=0o700)
        issues = set()
        for kind, ids in (("pullRequest", prs), ("issue", issues)):
            missing = sorted(n for n in ids if not (folder / f"{kind}-{n}.json").is_file())
            for nums in batched(missing, 16):
                repo, budget = request(project, kind, nums)
                write_public(folder, project, kind, nums, repo)
                print(project, kind, len(nums), budget["remaining"], flush=True)
                if budget["remaining"] < reserve:
                    raise RuntimeError("Quota reserve reached")
            extra = {}
            for n in sorted(ids):
                record = get(folder, kind, n)["item"]
                if more(record):
                    extra[n] = record
            for nums in batched(extra, 8):
                repo, budget = request(project, kind, nums, extra)
                for n in nums:
                    record = repo[f"n{n}"]
                    if kind == "pullRequest":
                        # Only expand discussions. Preserve the original same-project link filter.
                        record["closingIssuesReferences"] = extra[n]["closingIssuesReferences"]
                    if not unchanged(extra[n], record):
                        raise ValueError(f"Changed discussion for {project} {kind} {n}")
                write_public(folder, project, kind, nums, repo)
                print(project, kind, "expanded", len(nums), budget["remaining"], flush=True)
                if budget["remaining"] < reserve:
                    raise RuntimeError("Quota reserve reached")
            if kind == "pullRequest":
                for n in prs:
                    item = get(folder, kind, n)
                    issues.update(links(item["canonical"], item["item"]))


def titles(raw, only=None, reserve=3500):
    for project in requests(raw):
        if only and project not in only:
            continue
        folder = raw / "discussions" / project.replace("/", "__")
        ids = []
        for path in folder.glob("issue-*.json"):
            receipt = json.loads(path.read_text())
            n = receipt["number"]
            if receipt["item"] and not (folder / f"title-{n}.json").is_file():
                ids.append(n)
        for nums in batched(sorted(ids), 40):
            repo, budget = request(project, "title", nums)
            write_public(folder, project, "title", nums, repo)
            print(project, "titles", len(nums), budget["remaining"], flush=True)
            if budget["remaining"] < reserve:
                raise RuntimeError("Quota reserve reached")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--only", nargs="+")
    parser.add_argument("--titles", action="store_true")
    args = parser.parse_args()
    (titles if args.titles else gather)(args.raw.resolve(), args.only)
