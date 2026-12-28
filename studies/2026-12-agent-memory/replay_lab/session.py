"""Export a fresh, offline participant mount and a separate evaluator packet. No model invocation."""

import argparse
import json
import os
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from field_lab.checkout import inspect_tree
from field_lab.history import digest, git, show

from .catalog import catalog, encode, read_one
from .sources import RAW, SHA, checksum, inputs, repositories
from .timeline import load, visible


def iso(seconds):
    return datetime.fromtimestamp(seconds, UTC).isoformat()


def present(event):
    if digest(event["body"].encode()) != event["sha"]:
        raise ValueError("Document text changed")
    where = event.get("path", "")
    parts = [iso(event["at"]), event["url"], where, event.get("title", ""), event["body"]]
    return "\n".join(x for x in parts if x) + "\n"


def archive(group, docs, target, review=False):
    """Select only on past availability. Never read relevance, paths changed by the target or grades."""
    if target["request_status"] != "dated":
        raise ValueError("A verified historical request is required")
    key = target["id"]
    events = docs[key]
    (issue,) = [e for e in events if e["kind"] == "issue"]
    if (
        issue["at"] >= target["created"]
        or issue["sha"] != target["body"]
        or issue["url"] != target["issue"]
        or digest(issue["title"].encode()) != target["title_hash"]
    ):
        raise ValueError("Wrong issue version")
    files = {"request.txt": present(issue)}
    if review:
        files["request.txt"] = (
            "Review this integrated change and its consequences.\n\n" + files["request.txt"]
        )
    current = [e for e in events if e["kind"] == "issue_comment" and e["at"] < target["created"]]
    if review:
        current = [e for e in events if e["kind"] != "issue" and e["at"] <= target["available"]]
    if current:
        files["discussion.txt"] = "\n".join(present(e) for e in current)
    # A reviewer works after integration, so can also see intervening completed work.
    as_of = (
        dict(target, start=target["end"], base_time=target["available"], created=target["available"] + 1)
        if review
        else target
    )
    earlier = visible(group, as_of)
    for prior in earlier:
        when = [
            e for e in docs[prior["id"]] if e["at"] < as_of["created"] and e["at"] <= as_of["base_time"]
        ]
        rev = prior["landing"]
        if not SHA.fullmatch(rev):
            raise ValueError("Unrecognized commit")
        header = f"{iso(prior['available'])}\n{rev}\n{prior['pr']}\n"
        files[f"worklog/{rev}.txt"] = header + "\n" + "\n".join(present(e) for e in when)
    return files, earlier


def checkout(source, dest, rev):
    if not SHA.fullmatch(rev):
        raise ValueError("A full commit is required")
    dest.mkdir()
    git(dest, "init", "--quiet", "--template=", "--initial-branch=main")
    git(dest, "config", "core.hooksPath", "/dev/null")
    git(dest, "config", "gc.auto", "0")
    git(dest, "config", "core.autocrlf", "false")
    # Directed output still asks Git to create a temporary pack in the source mirror.
    # Stream to the destination object database so the source stays read-only.
    pack = git(source, "pack-objects", "--revs", "--quiet", "--stdout", data=(rev + "\n").encode())
    git(dest, "index-pack", "--stdin", data=pack)
    git(dest, "checkout", "--quiet", "-B", "main", rev)
    inspect_tree(dest)
    objects = set(
        git(dest, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
    )
    reachable = set(git(source, "rev-list", "--objects", "--no-object-names", rev).splitlines())
    if (
        objects != reachable
        or git(dest, "remote")
        or (dest / ".git/objects/info/alternates").exists()
        or show(dest, "rev-parse", "HEAD") != rev
        or git(dest, "status", "--porcelain")
        or show(dest, "write-tree") != show(source, "rev-parse", rev + "^{tree}")
    ):
        raise ValueError("Unsealed participant checkout")
    return len(objects)


def evaluator(raw, key):
    rec = catalog(raw)[key]
    if rec["flags"]:
        raise ValueError("Held-out task variant")
    source, filename, _ = rec["origin"]
    path, expected = next((p, h) for s, p, h, _ in inputs(raw) if s == source and p.name == filename)
    if checksum(path) != expected:
        raise ValueError("Recheck immutable source")
    data = read_one(raw, rec, grading=True)
    del data["problem_statement"]
    if (
        digest(data["patch"].encode()) != rec["code"]
        or digest(data["test_patch"].encode()) != rec["tests"]
    ):
        raise ValueError("Grading data changed")
    return data


def fingerprint(files):
    return digest(encode({n: digest(t.encode()) for n, t in files.items()}).encode())


def at_assignment(target):
    """The code stays fixed. The archive can include verified events before the PR opened."""
    if target["base_time"] >= target["created"]:
        raise ValueError("A pre-opening checkout is required")
    return dict(target, base_time=target["created"] - 1)


def materialize(raw, key, output, review=False, benchmark=False, *, assignment=None):
    output = output.resolve()
    if output.exists() or output.is_relative_to(raw.resolve()):
        raise ValueError("Choose a new directory outside the cache")
    all_records = load(raw)
    (target,) = [r for r in all_records if r["id"] == key]
    original = target["base"]
    if sum((review, benchmark, assignment is not None)) > 1:
        raise ValueError("Choose one point in time")
    if not review:
        if benchmark:
            rows = map(json.loads, (raw / "archive-audit.jsonl").read_text().splitlines())
            audit = next(r for r in rows if r["id"] == key)
        else:
            from .opening import adjust, table

            cut = table(raw)[key]
            target = adjust(target, cut)
            audit = cut["audit"]
        if audit["embedded"]:
            raise ValueError("Embedded project configuration requires separate review")
    project = target["repo"]
    repo = next(folder for name, folder, _ in repositories(raw) if name == project)
    group = [r for r in all_records if r["repo"] == project]
    docs = json.loads((raw / "events" / (project.replace("/", "__") + ".json")).read_text())
    files, earlier = archive(group, docs, target, review)
    rev = target["landing"] if review else target["base"]
    if assignment is not None:
        # Verify the original receipt before widening the archive clock.
        if (
            fingerprint(files) != audit["document_hash"]
            or len(earlier) != audit["archive_tasks"]
            or assignment["id"] != key
            or assignment["checkout"] != rev
            or assignment["opened"] != iso(target["created"])
        ):
            raise ValueError("Assignment does not match the audited snapshot")
        files, earlier = archive(group, docs, at_assignment(target))
        audit = dict(
            document_hash=assignment["documents"], archive_tasks=int(assignment["prior_documents"])
        )
    from .validate import safety

    if safety(repo, rev) != "checked":
        raise ValueError("Unsupported file or symlink in checkout")
    controls = evaluator(raw, key)
    if controls["base_commit"] != original:
        raise ValueError("Mismatched base")
    if target["base"] != original:
        controls.update(benchmark_base=original, base_commit=target["base"])
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staging = Path(tmp) / "pair"
        staging.mkdir(mode=0o700)
        private = staging / "private"
        public = staging / "participant"
        private.mkdir()
        public.mkdir()
        history = public / "repo"
        count = checkout(repo, history, rev)
        commits = set(git(history, "rev-list", "--first-parent", "HEAD").decode().splitlines())
        if any(t["landing"] not in commits for t in earlier) or (
            (target["landing"] in commits) != review
        ):
            raise ValueError("Inconsistent ancestry")
        hashes = {}
        for name, content in sorted(files.items()):
            f = public / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text(content)
            hashes[name] = digest(content.encode())
        facts = dict(
            id=key,
            review=review,
            snapshot="assignment"
            if assignment is not None
            else ("review" if review else ("benchmark" if benchmark else cut["state"])),
            rev=rev,
            objects=count,
            first_parent=len(commits),
            prior=len(earlier),
            prior_requests=sum(t["request_status"] == "dated" for t in earlier),
            documents=digest(encode(hashes).encode()),
            bytes=sum(len(s.encode()) for s in files.values()),
        )
        if not review and (
            facts["documents"] != audit["document_hash"] or facts["prior"] != audit["archive_tasks"]
        ):
            raise ValueError("Assignment no longer matches its audited archive")
        (private / "manifest.json").write_text(encode(dict(facts, files=hashes, target=target)) + "\n")
        (private / "control.json").write_text(encode(controls) + "\n")
        os.rename(staging, output)
    return facts


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    when = parser.add_mutually_exclusive_group()
    when.add_argument(
        "--benchmark", action="store_true", help="Use published base even if newer than the PR"
    )
    when.add_argument(
        "--review", action="store_true", help="Post-integration review at this task's merge"
    )
    parser.add_argument("key")
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    print(encode(materialize(args.raw, args.key, args.output, args.review, args.benchmark)))
