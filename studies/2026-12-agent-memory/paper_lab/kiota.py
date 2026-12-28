"""Check two cited sources and trace a comment and its neighboring rules through Git."""

import json
import subprocess
from functools import lru_cache

from field_lab.history import ENV, digest, git, show
from replay_lab.sources import RAW
from replay_lab.timeline import documents, get, timestamp
from review.citation_frame import PAPER, histories

from .collect import write

MIRROR = (RAW / "mirrors/microsoft__kiota.git").resolve()
RECORDS = RAW / "discussions/microsoft__kiota"
CODE = "src/Kiota.Builder/"
TEST = "tests/Kiota.Builder.Tests/"
SERVICE = CODE + "Plugins/PluginsGenerationService.cs"
WALKER = CODE + "Plugins/OpenApiPluginWalker.cs"
COUNTS = TEST + "Plugins/PluginsGenerationServiceTests.cs"
CITED = "f3d039d093cbf5a8e284bacabaceff966e8b9025"
CHAIN = next(r["events"] for r in histories() if r["project"] == "microsoft/kiota")


def node(n, kind="issue"):
    return get(RECORDS, kind, n)["item"]


def history(n):
    when = timestamp(node(n)["createdAt"])
    i = max(k for k, v in enumerate(CHAIN) if v[1] < when)
    assert all(v[1] < when for v in CHAIN[: i + 1])
    return dict(opened=when, position=i, revision=CHAIN[i][0])


def grep(rev, phrase, word):
    flags = ["-w"] if word else []
    c = subprocess.run(
        ["git", "-C", MIRROR, "grep", "-nIiF", *flags, "-e", phrase, rev],
        env=ENV,
        capture_output=True,
        timeout=360,
    )
    assert c.returncode in (0, 1) and (c.returncode == 1) == (not c.stdout)
    result = []
    for row in c.stdout.splitlines():
        head, name, n, text = row.split(b":", 3)
        assert head.decode() == rev and phrase.lower().encode() in text.lower()
        result.append([name.decode(), int(n), digest(text)])
    return result


def version(rev, path, a, b):
    data = git(MIRROR, "show", rev + ":" + path)
    assert len(data.splitlines()) >= b >= a
    part = b"\n".join(data.splitlines()[a - 1 : b])
    return dict(path=path, sha=digest(data), first=a, last=b, excerpt=digest(part))


def document(n):
    kind = "issue" if n == 4672 else "pullRequest"
    obj = node(n, kind)
    return [
        dict(url=q["url"], at=q["at"], sha=q["sha"])
        for q in documents(obj, "issue" if n == 4672 else "pr")
    ]


def follow():
    opening = history(4893)
    r = opening["revision"]
    forms = json.loads((PAPER / "kiota-external.json").read_bytes())["terms"]
    result = dict(opening=opening, forms=forms, terms={}, messages={})
    for term in [
        "AddPrimaryErrorMessage",
        "MessageProp",
        "PrimaryErrorMessage",
        "OpenApiPrimaryErrorMessageExtension",
        *forms,
    ]:
        result["terms"][term] = {k: grep(r, term, b) for k, b in [("all", False), ("word", True)]}
    for term in forms + ["primary error message"]:
        result["messages"][term] = show(
            MIRROR,
            "log",
            "--first-parent",
            "-i",
            "--fixed-strings",
            "--grep",
            term,
            "--format=%H",
            r,
        ).splitlines()
    result["commits"] = show(
        MIRROR,
        "log",
        "--first-parent",
        "-SOpenApiPrimaryErrorMessageExtension",
        "--format=%H",
        r,
        "--",
        "src",
    ).splitlines()
    result["sources"] = [
        version(r, path, a, b)
        for path, a, b in [
            (CODE + "Refiners/CommonLanguageRefiner.cs", 1504, 1539),
            (CODE + "Writers/CSharp/CodePropertyWriter.cs", 61, 65),
            (CODE + "Writers/ProprietableBlockExtensions.cs", 10, 12),
            (CODE + "Writers/ProprietableBlockExtensions.cs", 42, 47),
            (CODE + "KiotaBuilder.cs", 1084, 1088),
            (CODE + "Kiota.Builder.csproj", 47, 49),
            (CODE + "OpenApiDocumentDownloadService.cs", 113, 118),
            (TEST + "KiotaBuilderTests.cs", 2182, 2184),
        ]
    ]
    return result


def metadata():
    merge = node(4748, "pullRequest")["mergeCommit"]["oid"]
    assert show(MIRROR, "merge-base", merge, CITED) == CITED
    assert show(MIRROR, "merge-base", merge + "^2", CITED) == CITED
    assert node(5118, "pullRequest")["mergeCommit"]["oid"] == CHAIN[3673][0]
    assert merge == CHAIN[3454][0]
    return dict(
        opening=history(4945),
        citations=document(4672) + document(4748),
        contributor=CITED,
        merged=merge,
        committed=int(show(MIRROR, "show", "-s", "--format=%ct", CITED)),
        message=digest(git(MIRROR, "show", "-s", "--format=%B", CITED)),
    )


@lru_cache(maxsize=None)
def observe(oid):
    data = git(MIRROR, "cat-file", "blob", oid)
    raw = data.decode().splitlines()

    def hits(*tokens):
        return [i for i, s in enumerate(raw, 1) if all(t in s for t in tokens)]

    comments = hits("single empty 2XX")
    return dict(
        sha=digest(data),
        lines=len(raw),
        comments=comments,
        wordings=[digest(raw[n - 1].strip().encode()) for n in comments],
        replace=hits("operation.Responses = new OpenApiResponses"),
        group=hits('"2XX"'),
        clear=hits('responseItem.Value.Description = "Api Response"'),
        errors=hits("var errorResponses = ", ".Responses.Where"),
        drop=hits("operation.Responses.Remove("),
        single=hits("Assert.Single(resultDocument.", ".Responses)"),
        count=hits(
            "Assert.Equal(originalDocument.",
            ".Responses.Count",
            "resultDocument.",
            ".Responses.Count",
        ),
        less=hits(
            "Assert.Equal(originalDocument.",
            ".Responses.Count - 1",
            "resultDocument.",
            ".Responses.Count",
        ),
    )


def timeline():
    versions = CHAIN[3454:]
    files = [SERVICE, WALKER, COUNTS]
    keys = [r[0] + ":" + p for r in versions for p in files]
    data = (
        git(MIRROR, "cat-file", "--batch-check", data=("\n".join(keys) + "\n").encode())
        .decode()
        .splitlines()
    )
    assert len(data) == len(keys)
    unique = {}
    spans = []
    for idx, v in enumerate(versions):
        slot = []
        for j in range(idx * 3, idx * 3 + 3):
            if data[j] == keys[j] + " missing":
                slot.append(None)
            else:
                oid, kind, size = data[j].split()
                assert kind == "blob" and 0 < int(size) < 1024**2
                slot.append(oid)
                unique[oid] = observe(oid)
        if not spans or slot != spans[-1][2]:
            spans.append([idx + 3454, idx + 3454, slot])
        else:
            spans[-1][1] += 1
    return dict(files=files, blobs=unique, spans=spans)


if __name__ == "__main__":
    out = dict(extension=follow(), response=metadata(), trace=timeline())
    print(len(out["trace"]["spans"]), len(out["trace"]["blobs"]))
    write(PAPER / "kiota-history.json", out)
