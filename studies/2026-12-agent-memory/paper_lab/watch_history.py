"""Build ordered cards with subject and changes on just the marked path.

Keep diagnostics on drift out of the cards. Bind the entire zero-context Git
diff to the before and after bytes for each visit, including file absence.
"""

import argparse
import json
from pathlib import Path

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from review.upkeep_calendar import calendar, near, sample
from review.upkeep_frame import P, sha

from .backrefs import entries
from .other_witnesses import rank, scrub
from .score import lines
from .watch_points import HUNK, line_text


def delta(repo, a, b, path):
    return git(
        repo,
        "diff",
        "-U0",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        a,
        b,
        "--",
        ":(literal)" + path,
    ).decode()


def changes(raw, before, after):
    # Validate added and removed lines and all the intervening context.
    prev = post = old_end = new_end = 0
    runs = []
    terms = []
    for i, s in enumerate(raw.split("\n"), 1):
        m = HUNK.match(s)
        if m:
            assert prev == old_end and post == new_end
            j, u, k, v = map(int, (m[1], m[2] or "1", m[3], m[4] or "1"))
            lo = j - int(u > 0)
            hi = k - int(v > 0)
            assert lo >= prev and hi >= post and before[prev:lo] == after[post:hi]
            prev, post = lo, hi
            old_end = prev + u
            new_end = post + v
            runs.append([j, u, k, v])
        elif runs and s.startswith(("+", "-")):
            if s[0] == "+":
                assert after[post] == s[1:]
                post += 1
            else:
                assert before[prev] == s[1:]
                prev += 1
            terms.append((i, s, runs[-1]))
    assert prev == old_end and post == new_end and before[prev:] == after[post:]
    return runs, terms


def clip(line, terms, size):
    s = " ".join(scrub(line).split())
    if len(s) <= size:
        return s
    offset = min((s.lower().find(t) for t in terms if t in s.lower()), default=0)
    start = max(0, offset - size // 3)
    return s[:1] + "…" + s[start : start + size] + "…" if start else s[:size] + "…"


def excerpt(x, terms, sites):
    options = []
    for i, s, (j, count, _, _) in x:
        if not s[1:].strip():
            continue
        a, b = rank(s[:4000], terms)
        meet = any(j - 4 <= t <= j + count + 3 for t in sites)
        score = (2 * int(meet) + a, a, min(6, b), int(s.startswith("+")), min(40, len(s.strip())))
        options.append((score, i, s))
    out = []
    for score, i, s in sorted(options, key=lambda v: v[0], reverse=True):
        if out and not score[0]:
            break
        if any(t == s for _, t in out):
            continue
        out.append((i, s))
        if len(out) >= 2:
            break
    return [[i, clip(s, terms, 137)] for i, s in sorted(out)]


def read(repo, t, pos, present):
    if not present:
        return []
    assert present in (1, 2)
    data = git(repo, "cat-file", "blob", pos + ":" + t["path"])
    assert len(data) <= 4 * 1024**2 and b"\0" not in data
    return line_text(data)


def collect(repo, report, messages, total):
    t, text, terms, visits, out = report
    original = read(repo, t, t["landing"], int(t["line"] > 0))
    target = original[t["line"] - 1] if original else None
    assert not original or sha(target) == t["digest"]

    def locate(doc):
        return [i for i, v in enumerate(doc, 1) if v == target]

    prev = original
    sites = locate(prev)
    assert len(sites) == t["copies"]
    record = dict(n=t["n"], origin=sites, events=[], outside=out)
    views = []
    for v in visits:
        rev, at, msg = messages[v["pos"]]
        assert v["rev"] == rev and v["at"] == at
        raw = delta(repo, v["prev"], rev, t["path"])
        after = read(repo, t, rev, v["new"])
        edits, changeset = changes(raw, prev, after)
        found = locate(after)
        title = clip(msg.partition("\n")[0], terms, 92)
        shown = excerpt(changeset, terms, sites)
        display = [title, shown]
        views.append(display)
        record["events"].append(
            dict(
                **v,
                edits=edits,
                before=sites,
                after=found,
                close=near(sites, found, edits),
                digest=sha(raw),
                lines=len(raw.split("\n")),
                changed=len(changeset),
                subject=sha(msg),
                card=sha(json.dumps(display)),
                show=[i for i, s in shown],
            )
        )
        sites = found
        prev = after
    last = visits[-1]["new"] if visits else int(t["line"] > 0)
    assert prev == read(repo, t, t["tip"], last)
    record["tip"] = sites
    selected = sample(t, record["events"], total)
    for v in record["events"]:
        v["inspect"] = v["rev"] in selected
    return record, views


def main(root):
    repos = {k: r for k, r, _ in repositories(RAW)}
    folder = root / "questions/channels/upkeep"
    reports = list(calendar())
    total = sum(len(r[3]) for r in reports)
    output = []
    cache = {}
    for r in reports:
        t = r[0]
        q = t["project"]
        path = folder / (str(t["n"]) + ".jsonl")
        if not path.exists():
            if q not in cache:
                cache[q] = list(entries(repos[q], t["tip"]))
            lines(path, collect(repos[q], r, cache[q], total))
        record, views = map(json.loads, path.read_text().splitlines())
        assert record["n"] == t["n"] and len(views) == len(record["events"]) == len(r[3])
        for v, show in zip(record["events"], views, strict=True):
            assert v["card"] == sha(json.dumps(show))
        output.append(record)
        print("Collected", t["n"], len(record["events"]), flush=True)
    lines(P / "upkeep-paths.jsonl", output)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    main(p.parse_args().root)
