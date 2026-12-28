"""Link Git findings, authored tests and sanitized discussion receipts for Helm."""

import re
from datetime import datetime, timezone

from field_lab.history import digest, git, show
from review.citation_frame import PAPER

from .lint_build import ATTEMPT, EXTRA, FIX, MID, NEW, OLD, OPEN, REPO, ROOT, START, mirror, rev
from .score import get, lines

PROD = "pkg/lint/rules/template.go"
ACTION = "pkg/action/lint_test.go"
WORDS = (
    "8033",
    "11586",
    "31019",
    "32208",
    "--strict",
    "schema",
    "warning",
    "umbrella",
    "CI",
    "directory",
    "optional",
    "load",
)


def markers(b):
    lower = b.lower()
    return dict(
        sha256=digest(b.encode()),
        bytes=len(b.encode()),
        words=[
            w for w in WORDS if (bool(re.search(r"\bCI\b", b)) if w == "CI" else w.lower() in lower)
        ],
    )


def timeline(material):
    for r in material["info"]:
        stamp = dict(
            number=r["number"], created=r["created_at"], updated=r["updated_at"], url=r["url"]
        )
        if "head_sha" in r:
            stamp.update(
                proposed=r["head_sha"],
                merged_at=r["merged_at"],
                landed=r["merge_commit_sha"] if r["merged_at"] else None,
            )
        yield dict(**stamp, **markers(r["body"]))
        for q in r["comments"]:
            yield dict(
                number=r["number"],
                created=q["created_at"],
                updated=q["updated_at"],
                url=q["url"],
                **markers(q["body"]),
            )


def event(h):
    repo = mirror(h)
    raw = git(repo, "show", "-s", "--format=%B", h)
    stamp = show(repo, "show", "-s", "--format=%ct", h)
    parents = show(repo, "show", "-s", "--format=%P", h).split()
    return dict(
        head=h,
        time=datetime.fromtimestamp(int(stamp), timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        parents=parents,
        **markers(raw.decode()),
    )


def blame(h, path, left, right, options):
    raw = show(REPO, "blame", "--line-porcelain", *options, f"-L{left},{right}", h, "--", path)
    ids = re.findall(r"(?m)^([a-f0-9]{40}) \d+ \d+(?: \d+)?$", raw)
    assert len(ids) == right - left + 1
    return ids


def positions(h, opts, focus):
    def log(*args):
        rest = list(args)
        if "--" in args:
            rest.insert(args.index("--"), h)
        else:
            rest.append(h)
        res = git(REPO, "log", "--format=%H", *opts, *rest)
        items = res.decode().splitlines()
        assert len(items) == len(set(items))
        return dict(
            total=len(items),
            position=items.index(focus) + 1 if focus in items else None,
            first=items[:20],
            receipt=digest(res),
        )

    def message(*words):
        return log("--fixed-strings", "-i", "--all-match", *["--grep=" + w for w in words])

    return dict(
        file=log("--", PROD),
        action=log("--", ACTION),
        by_function=log("-GvalidateTemplatesDir|templatesDirExist", "--", PROD),
        by_error=log("-Sdirectory not found", "--", PROD),
        by_condition=log("-Sif fi, err := os.Stat(templatesPath); err == nil", "--", PROD),
        by_description=message("templates directory"),
        by_subject=message("template", "warning"),
        by_number=message("#8033"),
        by_flag=message("--strict", "template"),
    )


def anchor(h, path, left, right, *tokens):
    item = h + ":" + path
    oid = show(REPO, "rev-parse", item)
    raw = git(REPO, "show", item)
    section = raw.splitlines()[left - 1 : right]
    assert len(section) == right - left + 1
    b = b"\n".join(section)
    assert all(w.encode() in b for w in tokens), (item, b[:150])
    return dict(
        head=h, path=path, first=left, last=right, oid=oid, digest=digest(b), tokens=list(tokens)
    )


def main():
    doc = get(ROOT / "results/discussions.json")
    patch = git(EXTRA, "diff", "--abbrev=11", "--no-textconv", "--no-ext-diff", OPEN, ATTEMPT)
    assert patch == doc["patch"].encode() and doc["parent"] == OPEN
    assert git(EXTRA, "show", "-s", "--format=%P", ATTEMPT).decode().strip() == OPEN
    records = list(timeline(doc))
    assert len({r["url"] for r in records}) == len(records)
    base = rev(START + "^")
    parent = rev(MID + "^")
    branch = show(
        REPO, "rev-list", "--reverse", "--first-parent", base + ".." + rev(MID + "^2")
    ).splitlines()
    ids = [
        rev(OLD + "^"),
        rev(OLD + "^2"),
        OLD,
        base,
        *branch,
        rev("cd5ae5b19"),
        parent,
        MID,
        FIX,
        OPEN,
        ATTEMPT,
        rev(NEW + "^"),
        NEW,
    ]
    events = [event(h) for h in ids]
    traces = []
    for h in (base, parent):
        for mode, opts, focus in (
            ("default", [], rev(OLD + "^2")),
            ("main", ["--first-parent"], OLD),
        ):
            sites = dict(
                implementation=blame(h, PROD, 198, 201, opts),
                call=blame(h, PROD, 57, 60, opts),
                test=blame(h, ACTION, 157, 162, opts),
            )
            traces.append(
                dict(head=h, mode=mode, focus=focus, sites=sites, queries=positions(h, opts, focus))
            )
    evidence = []
    for h in (base, parent):
        evidence.extend(
            [
                anchor(h, PROD, 57, 62, "WarningSev", "optional", "return"),
                anchor(h, PROD, 197, 204, "os.Stat", "== nil", "not a directory"),
                anchor(
                    h,
                    ACTION,
                    147,
                    165,
                    "chartWithNoTemplatesDir",
                    "Strict = true",
                    "!= 0",
                    "no errors",
                ),
                anchor(
                    h,
                    "pkg/action/lint.go",
                    55,
                    76,
                    "l.Strict",
                    "support.WarningSev",
                    "msg.Severity >= lowestTolerance",
                ),
                anchor(h, "pkg/cmd/lint.go", 148, 148, "fail on lint warnings"),
            ]
        )
    evidence.extend(
        [
            anchor(OLD, ACTION, 152, 158, "!= 0", "no errors"),
            anchor(MID, ACTION, 157, 163, "!= 1", "one error"),
            anchor(NEW, ACTION, 147, 155, "8033", "Strict = true", "assert.Empty"),
        ]
    )
    checks = dict(
        patch=digest(patch), length=len(patch), commits=events, locations=evidence, search=traces
    )
    lines(PAPER / "helm-discussion.jsonl", records)
    lines(PAPER / "helm-search.jsonl", [checks])


if __name__ == "__main__":
    main()
