"""Recover one concrete address per landed decision from the original patch."""

import re

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from review.citation_frame import histories
from review.upkeep_frame import P, select, sha

from .other_witnesses import patch
from .score import lines

HUNK = re.compile(r"^@@ -(\d+)(?:,(\d+))? \+(\d+)(?:,(\d+))? @@")


def locate(paths, body, target):
    k = -1
    now = None
    for i, x in enumerate(body.split("\n"), 1):
        if x.startswith("diff --git "):
            k += 1
            now = None
        match = HUNK.match(x)
        if i == target:
            assert 0 <= k < len(paths)
            if match or now is None:
                return paths[k], 0, "header", ""
            if x.startswith("-"):
                return paths[k], 0, "deleted", ""
            assert x[:1] in (" ", "+")
            return paths[k], now, "added" if x.startswith("+") else "context", x[1:]
        if match:
            now = int(match[3])
        elif now is not None and x.startswith((" ", "+")):
            now += 1
    raise ValueError("No such line")


def line_text(data):
    lines = data.decode().split("\n")
    if lines[-1] == "":
        lines.pop()
    return lines


def extension(doc, j, current):
    points = [i for i, v in enumerate(doc, 1) if v == current]
    bound = min(5, j - 1)
    for offset in range(bound + 1):
        if (
            sum(doc[i - 1 - offset : i] == doc[j - 1 - offset : j] for i in points if i > offset)
            == 1
        ):
            return j - offset
    return j - bound


def run():
    hs = {h["project"]: h["events"] for h in histories()}
    projects = {a: b for a, b, _ in repositories(RAW)}
    anchors = []
    for q, files, text, terms in select():
        repo = projects[q["project"]]
        before = hs[q["project"]][q["pos"] - 1][0]
        names, delta = patch(repo, before, q["landing"])
        assert names == files
        path, j, tag, v = locate(files, delta, q["patch"])
        copies = extend = 0
        if j:
            doc = line_text(git(repo, "cat-file", "blob", q["landing"] + ":" + path))
            assert v and v == doc[j - 1]
            copies = doc.count(v)
            extend = extension(doc, j, v)
        print(q["n"], tag, path, j, copies, extend)
        anchors.append(
            dict(
                **q,
                path=path,
                line=j,
                style=tag,
                digest=sha(v) if j else "",
                copies=copies,
                extend=extend,
            )
        )
    lines(P / "upkeep-sites.jsonl", anchors)


if __name__ == "__main__":
    run()
