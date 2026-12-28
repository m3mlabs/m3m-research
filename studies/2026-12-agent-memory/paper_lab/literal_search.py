"""Add whole-message hits for terms in review edits missing from the production index."""

import re
from collections import Counter, defaultdict

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.advance import read as recent
from review.citation_frame import PAPER, histories, sha
from review.citation_history import read as past
from review.citation_patches import CAP
from review.verify import records

from .backrefs import entries, visible
from .citation_patches import DIFF, HEX, SETTINGS, WORDS, parse
from .citation_search import tokens
from .score import lines


def edited_bytes(raw):
    active = False
    edits = []
    for part in raw[:CAP].split(b"\n"):
        if part.startswith(b"diff --git "):
            active = False
        if part.startswith(b"@@ "):
            active = True
        if active and part[:1] in (b"+", b"-"):
            edits.append(part[1:])
    return b"\n".join(edits).lower()


def links(body, revision, pulls):
    ids = set(re.findall(rb"(?<![a-z0-9_])[a-f0-9]{7,40}(?![a-z0-9_])", body))
    refs = set(re.findall(rb"(?:#|/(?:issues|pull)/)([1-9][0-9]*)(?![0-9])", body))
    return dict(
        object=any(revision.encode().startswith(w) for w in ids),
        pull=any(str(n).encode() in refs for n in pulls),
    )


def study(repo, events, ordinary, patch, wanted):
    name = ordinary["project"]
    assert name == patch["project"]
    other = {v: k for k, v in enumerate(ordinary["hashes"])}
    index = {v: k for k, v in enumerate(patch["hashes"])}
    owners = {v[0]: v[2] for v in events}
    jobs = []
    terms = set()
    extras = {}
    for q in patch["queries"]:
        goal = wanted.get(q["head"])
        if goal is None:
            continue
        i = q["pos"]
        previous = events[i - 1][0]
        assert events[i][0] == q["head"] and goal["query"]["parent"] == previous
        raw = git(repo, *SETTINGS, "diff", *DIFF, previous, q["head"], "--")
        assert digest(raw) == q["diff"] == goal["query"]["patch"]
        assert len(raw) == goal["query"]["size"]
        body = edited_bytes(raw)
        counted = Counter(
            w for w in WORDS.findall(body) if not w.isdigit() and not HEX.fullmatch(w)
        )
        assert counted <= parse(raw)
        found = []
        for word, count in counted.items():
            w = word.decode("ascii")
            h = sha(w)
            k = index[h]
            found.append([k, count])
            terms.add(w)
            if h not in other:
                extras[k] = w
        j = goal["older"]
        jobs.append(
            dict(
                pos=i,
                head=q["head"],
                tag=digest(body),
                query=sorted(found),
                **links(body, j, owners[j]),
            )
        )
    n = len(ordinary["lengths"])
    assert len(patch["manifest"]) == n + 1
    observed = defaultdict(list)
    for i, (rev, date, text) in enumerate(entries(repo, events[n][0])):
        assert events[i][:2] == [rev, date]
        if i == n:
            break
        words = tokens(visible(text))
        assert sum(words.values()) == ordinary["lengths"][i]
        for w, count in words.items():
            if w in terms:
                observed[w].append([i, count])
    assert i == n
    for w in terms:
        if sha(w) in other:
            assert ordinary["postings"][other[sha(w)]] == observed[w]
    print(name, len(jobs), len(terms), len(extras), flush=True)
    return dict(
        project=name,
        tip=events[n][0],
        queries=jobs,
        extra=[[j, [k for k, _ in observed[w]]] for j, w in sorted(extras.items())],
    )


def collect():
    mirrors = {n: m for n, m, _ in repositories(RAW)}
    catalog = {p["project"]: p["events"] for p in histories()}
    slates = records("slates")
    scheduled = set()
    for period, reader, label in (("past", past, "patches"), ("recent", recent, "patch")):
        jobs = {r["id"]: r for r in slates if r["period"] == period}
        for search, changes in zip(reader("search"), reader(label), strict=True):
            name = search["project"]
            events = catalog[name]
            case = study(mirrors[name], events, search, changes, jobs)
            for row in case["queries"]:
                assert row["head"] not in scheduled
                scheduled.add(row["head"])
            yield dict(period=period, **case)
    assert scheduled == {s["id"] for s in slates}


if __name__ == "__main__":
    lines(PAPER / "literal-terms.jsonl", collect())
