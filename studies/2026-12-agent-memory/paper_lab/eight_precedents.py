"""Verify the eight informed searches with Git and an independent message scan."""

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER
from review.verify import records, rows

from .backrefs import entries
from .citation_patches import DIFF, SETTINGS
from .literal_search import edited_bytes
from .score import lines


def plan():
    records = {}
    for line in (PAPER / "eight-precedents.md").read_text().splitlines():
        if line.startswith("|") and line.count(chr(96)) == 4:
            project, later, phrase = line.split("|")[1:4]
            x, y = project.split()
            key = (y, later.strip())
            assert key not in records
            records[key] = phrase.split(chr(96))[1::2]
    return records


def verify_queries():
    mirrors = {n: m for n, m, _ in repositories(RAW)}
    items = plan()
    wanted = [r for r in rows("removed-lines") if r["gap"] == r["left"] == "1"]
    assert len(items) == len(wanted) == 8
    shots = {s["id"]: s["query"] for s in records("slates")}
    for r in wanted:
        older, later = r["earlier"], r["later"]
        name = r["project"]
        repo = mirrors[name]
        words = items.pop((older[:7], later[:7]))
        query = shots[later]
        before = query["parent"]
        data = git(repo, *SETTINGS, "diff", *DIFF, before, later, "--")
        assert query["patch"] == digest(data)
        result = (
            git(
                repo,
                *SETTINGS,
                "log",
                "--first-parent",
                "--no-notes",
                "--all-match",
                "--fixed-strings",
                "--regexp-ignore-case",
                "--format=%H",
                *("--grep=" + w for w in words),
                before,
            )
            .decode()
            .splitlines()
        )
        body = edited_bytes(data)
        check = []
        for i, (h, _, v) in enumerate(entries(repo, before)):
            if all(w.lower() in v.lower() for w in words):
                check.append(h)
        assert i + 1 == query["pos"] and h == before and result == check[::-1], (
            name,
            result,
            check,
        )
        hit = result.index(older) + 1 if older in result else 0
        info = dict(
            project=name,
            earlier=older,
            later=later,
            before=before,
            terms=words,
            present=[w.lower().encode() in body for w in words],
            matches=result,
            position=hit,
        )
        print(older[:8], words, len(result), hit, info["present"], flush=True)
        yield info
    assert not items


if __name__ == "__main__":
    lines(PAPER / "eight-queries.jsonl", verify_queries())
