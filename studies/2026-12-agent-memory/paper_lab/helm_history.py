"""Check the full lifetime of two Helm artifacts and a parallel regression fix."""

import json
import tempfile
from pathlib import Path

from field_lab.history import digest, git, show
from native_lab.world import isolated

from .citation_review import BINARY, invoke
from .collect import sha, write
from .design import ROOT
from .helm import REPO, source
from .routes import prepare
from .workspace import CLI

START = "991744bd3e880cd7c0d233af523ee959cf51eb92"
MOVE = "726b2f6f0368b310174c62ffbc881f387d9fc32b"
LATER = "65706a4984cb0a9ee096a35ebbdd4d40dd102d06"
OPEN = "7000db1ec0a3feeeca6a8d971d25bc6174ea7fa2"
TIP = json.loads((ROOT / "replay_lab/mirrors.json").read_text())["helm/helm"]["tip"]
FIX = "e87f81563788f311e7a5a7640385c003d5d6096b"
LATE = "c3ad0c724265abb1b79d0ea5b6928978d10e1871"
CODE = "pkg/chartutil/coalesce.go"
TEST = "pkg/chartutil/coalesce_test.go"
OLD = "cmd/helm/repo_update.go"
NEW = "pkg/cmd/repo_update.go"
OT, NT = [x[:-3] + "_test.go" for x in (OLD, NEW)]
FLAG = "fail-on-repo-update-fail"
NOTE = "Helm 3 uses an opt-in error on a failed repository update for compatibility. Revisit this flag and default at Helm 4. See issue 10016."


def date(rev):
    return int(show(REPO, "show", "-s", "--format=%ct", rev))


def timeline(first, last):
    revs = show(REPO, "rev-list", "--reverse", "--first-parent", f"{first}^1..{last}").splitlines()
    assert revs[0] == first and revs[-1] == last
    return revs


def blobs(seq, files):
    requests = [q + ":" + p for q in seq for p in files]
    r = (
        git(REPO, "cat-file", "--batch-check", data=("\n".join(requests) + "\n").encode())
        .decode()
        .splitlines()
    )
    cells = {}
    for key, answer in zip(requests, r, strict=True):
        if answer == key + " missing":
            continue
        obj, typ, size = answer.split()
        assert typ == "blob" and 0 < int(size) < 200000
        cells[key] = obj
    for rev in seq:
        yield {p: cells[rev + ":" + p] for p in files if rev + ":" + p in cells}


def follow():
    seq = timeline(START, TIP)
    assert seq[seq.index(LATER) - 1] == OPEN
    comment = source(START, OLD, 73, 75)
    assert "issues/10016" in comment and "Helm 4" in comment and FLAG in comment
    keys = [source(START, OT, n, n).split('"')[1] for n in [221, 238]]
    assert all(FLAG in s for s in keys)
    series = []
    changes = []
    active = None
    for rev, files in zip(seq, blobs(seq, [OLD, NEW, OT, NT]), strict=True):
        assert set(files) in ({OLD, OT}, {NEW, NT})
        series.append(rev)
        if active == files:
            changes[-1]["last"] = rev
            changes[-1]["n"] += 1
            continue
        active = files
        code, test = (OLD, OT) if OLD in files else (NEW, NT)
        command = source(rev, code)
        tests = source(rev, test)
        at = command.index(comment) if comment in command else None
        line = command[:at].count("\n") + 1 if at is not None else None
        assert not line or source(rev, code, line, line + 2) == comment
        assert files[code] == show(REPO, "rev-parse", rev + ":" + code)
        hits = [[n for n, v in enumerate(tests.splitlines(), 1) if k in v] for k in keys]
        changes.append(
            dict(
                first=rev,
                last=rev,
                n=1,
                at=date(rev),
                code=code,
                test=test,
                blobs=files,
                exact=line,
                flag=command.count(FLAG),
                condition="if len(repoFailList) > 0 {" in command,
                names=tests.count(FLAG),
                diagnostics=hits,
            )
        )
    attribution = {}
    for path, begin, end in [(NEW, 74, 76), (NT, 219, 219), (NT, 236, 236)]:
        blame = show(
            REPO,
            "blame",
            "--first-parent",
            "--line-porcelain",
            "-L",
            f"{begin},{end}",
            OPEN,
            "--",
            path,
        )
        attribution[path + f":{begin}"] = [
            row[:40]
            for row in blame.splitlines()
            if len(row.split()) >= 3 and len(row.split()[0]) == 40 and row.split()[1].isdigit()
        ]
    return dict(
        series=series,
        tip_date=date(TIP),
        segments=changes,
        attribution=attribution,
        message_hash=[digest(v.encode()) for v in keys],
        comment_hash=digest(comment.encode()),
    )


def parallel():
    corrected = "3b68afc1c820d456e8281a6e6911af59c4b661c8"
    assert show(REPO, "rev-parse", FIX + "^2") == corrected
    seq = timeline(FIX, LATE)
    file_versions = list(blobs(seq, [CODE, TEST]))
    assert all(set(t) == {CODE, TEST} for t in file_versions)
    assert all(
        set(show(REPO, "diff", "--name-only", rev + "^", rev).splitlines()) == {CODE, TEST}
        for rev in (FIX, LATE)
    )
    earlier = source(FIX, TEST)
    later = source(LATE, TEST)
    assert "pequod.ahab.global.nested.foo" in earlier and "pequod.global.nested.foo" in earlier
    assert "no value" in source(FIX, TEST, 145, 145)
    assert "nested2" not in earlier
    assert "dg[key] = val" in source(FIX, CODE, 132, 132)
    added = [n for n, v in enumerate(later.splitlines(), 1) if "global.nested2." in v]
    return dict(
        first=FIX,
        patch=corrected,
        second=LATE,
        series=seq,
        at=[date(FIX), date(LATE)],
        blobs=file_versions,
        assertions=added,
    )


def deliveries():
    assert sha(CLI) == BINARY
    assert set(show(REPO, "diff", "--name-only", OPEN, LATER).splitlines()) == {NEW, NT}
    rows = []
    with tempfile.TemporaryDirectory(prefix="helm-flag-") as td:
        root = Path(td).resolve()
        files = {OLD, OT, NEW, NT}

        def visit(rev, paths):
            lines = show(REPO, "ls-tree", "-r", rev, "--", *sorted(paths)).splitlines()
            assert len(lines) == len(paths) and all(t.startswith("100644 blob ") for t in lines)
            g("checkout", "-qB", "main", rev)
            assert all(
                not (repo / p).is_symlink()
                and (repo / p).read_bytes() == git(REPO, "show", rev + ":" + p)
                for p in paths
            )
            assert all(not (repo / p).exists() for p in files - paths)

        repo, g = prepare(root, REPO, files, START)
        for target in [OLD + ":73-75", OT + ":221"]:
            env = isolated(root / str(len(rows)))

            def call(*args):
                return invoke(CLI, repo, env, *args)

            visit(START, {OLD, OT})
            m = call("link", target, "--reason", NOTE)
            assert call("confirm", m["id"], "--expect", m["token"])["tier"] == "confirmed"
            visit(OPEN, {NEW, NT})
            seen = {}
            for loc in [NEW + ":76", NT + ":219"]:
                item = call("lookup", loc)
                seen[loc] = any(x["reason"] == NOTE for s in item["sites"] for x in s["raises"])
            drift = call("drift", "--all", "--max-rows", "all")
            pending = any(m["reason"] == NOTE for group in drift["groups"] for m in group["raises"])
            visit(LATER, {NEW, NT})
            reply = call("review", "HEAD^1..HEAD", "--max-rows", "all")
            assert reply["selection"]["base"] == OPEN
            assert all(m["reason"] == NOTE and m["tier"] == "confirmed" for m in reply["mems"])
            rows.append(
                dict(
                    target=target,
                    prior=pending,
                    seen=seen,
                    sections=[m["sections"] for m in reply["mems"]],
                )
            )
    return dict(binary=BINARY, text=NOTE, rows=rows)


if __name__ == "__main__":
    result = dict(flag=follow(), parallel=parallel(), reminder=deliveries())
    path = ROOT / "paper/helm-history.json"
    if path.is_file():
        assert result == json.loads(path.read_text())
    else:
        write(path, result)
    print("Checked inline note and parallel moves")
