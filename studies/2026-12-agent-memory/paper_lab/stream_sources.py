"""Dated commit and line evidence for a question and a later repair in Black."""

import json
import re

from field_lab.history import digest, git, show
from review.citation_frame import histories
from review.stream_ledger import PHASES

from .score import stable
from .stream_cases import REPO, ROOT


def lookup(rev, word):
    all_files = []
    for info in git(REPO, "ls-tree", "-rz", rev).rstrip(b"\0").split(b"\0"):
        key, p = info.split(b"\t")
        mode, kind, h = key.split()
        if kind != b"blob":
            continue
        all_files.append((p, h))
    # Keep a digest and the exact attribution for each matching line.
    lines = git(REPO, "grep", "-n", "-I", "-i", word, rev, "--").splitlines()
    locations = []
    for row in lines:
        _, p, n, data = row.split(b":", 3)
        h = dict(all_files)[p].decode()
        blame = git(
            REPO,
            "blame",
            "--line-porcelain",
            "-L",
            n.decode() + "," + n.decode(),
            rev,
            "--",
            p.decode(),
        )
        locations.append(
            dict(
                file=p.decode(),
                blob=h,
                n=int(n),
                line=digest(data),
                blame=blame.split()[0].decode(),
            )
        )
    return locations


def earlier(rev):
    cited = show(
        REPO, "log", "--first-parent", "--format=%H", "-S", "detach", rev, "--", "black.py"
    ).splitlines()
    relevant = show(
        REPO, "log", "--first-parent", "-i", "--format=%H", "--grep=detach", rev
    ).splitlines()
    return dict(rev=rev, tree=lookup(rev, "detach"), changed=cited, mentions=relevant)


def record(rev, f):
    body = git(REPO, "show", rev + ":" + f)
    selected = {}
    patterns = {
        "wrap": rb"f = wrap_stream_for_windows\(f\)",
        "detach": rb"\bf\.detach\(\)",
        "override": rb"f\.detach = lambda",
        "return": rb"return wrap_stream\(f,",
        "tests": rb"def test_(piping|expression)_diff",
        "target": rb"^target-version =",
        "ci": rb"pip install .*\.\[d\]",
        "color": rb"colorama>=",
        "syntax": rb"^\(\*starred\)$",
    }
    for tag, pattern in patterns.items():
        hits = [j for j, line in enumerate(body.splitlines(), 1) if re.search(pattern, line)]
        if hits:
            selected[tag] = hits
    r = dict(file=f, sha=digest(body), blob=show(REPO, "rev-parse", rev + ":" + f), hits=selected)
    if f == "black.py" and rev == PHASES["merged"][0]:
        r["review"] = digest(b"\n".join(body.splitlines()[794:797]))
    return r


def collect():
    events = next(k["events"] for k in histories() if k["project"] == "psf/black")
    prior = [earlier(events[i][0]) for i in (648, 649, 688)]
    records = {}
    for phase, (rev, src) in PHASES.items():
        files = [
            src,
            "tests/test_black.py",
            "tests/data/expression.py",
            "pyproject.toml",
            "setup.py",
        ]
        if phase == "merged":
            files += [".github/workflows/test.yml", ".appveyor.yml", ".travis.yml"]
        records[phase] = [record(rev, f) for f in files]
    revisions = show(
        REPO, "rev-list", "--first-parent", "--reverse", PHASES["repair"][0]
    ).splitlines()
    assert revisions == [q[0] for q in events[:819]]
    changes = show(
        REPO,
        "log",
        PHASES["repair"][0],
        "--first-parent",
        "--format=%H",
        "-S",
        "f.detach = lambda",
        "--",
        "black.py",
        "src/black/__init__.py",
    ).splitlines()
    return dict(
        prior=prior,
        lookup=records,
        release=show(REPO, "rev-parse", "20.8b1^{commit}"),
        changes=changes,
    )


if __name__ == "__main__":
    info = collect()
    print(info["prior"][-1])
    print([r["hits"] for r in info["lookup"]["merged"]])
    stable(ROOT / "paper/black-history.json", json.dumps(info, sort_keys=True, indent=2) + "\n")
