"""Inspect a change and fixed lexical routes to evidence outside one report.

Run at integration first. Later witnesses have their own release after coding.
No checkout, network, access to the original channels, or project code execution.
"""

import argparse
import itertools
import json
import re
import subprocess
from collections import Counter
from pathlib import Path

from field_lab.history import ENV, git
from replay_lab.sources import RAW, repositories
from review.citation_frame import sha
from review.other_claims import FOLDER, P, frame
from review.pack import PRIVATE

from .backrefs import entries
from .channel_cards import read_windows
from .intent import clean
from .score import lines

LIMIT = 15000
WIDTH = 600
TOP = 8


def scrub(s):
    s = PRIVATE.sub("[redacted]", clean(s))
    s = re.sub(r"(?i)(?:[a-z]+://)[^\s<>]{100,}", "[long link]", s)
    return re.sub("•+", "[…]", s)


def rank(text, terms):
    value = text.lower()
    counts = [value.count(q) for q in terms]
    return sum(k > 0 for k in counts), sum(counts)


def chunks(text, width=WIDTH):
    block = []
    chars = 0
    for i, s in enumerate(text.split("\n"), 1):
        s = " ".join(s.split())
        if s:
            for j in range(0, len(s), width):
                piece = s[j : j + width]
                if chars and chars + len(piece) + 1 > width:
                    yield block
                    block = []
                    chars = 0
                block.append([i, piece])
                chars += len(piece) + 1
    if block:
        yield block


def displayed(target, kind, body, terms, options=None):
    text = "\n".join(v[1] for v in body)
    loc = dict(
        target=target,
        kind=kind,
        begin=body[0][0],
        end=body[-1][0],
        score=rank(text, terms),
        chars=len(text),
        digest=sha(json.dumps(body)),
    )
    if options:
        loc.update(options)
    return loc, body


def archive(docs, terms):
    # A long earlier message can occupy only one slot.
    candidates = []
    seen = 0
    for loc, kind, order, text in docs:
        seen += 1
        if not any(q in text.lower() for q in terms):
            continue
        blocks = [displayed(loc, kind, b, terms) for b in chunks(scrub(text))]
        if not blocks:
            continue
        record = max(blocks, key=lambda x: x[0]["score"])
        if record[0]["score"][0]:
            candidates.append((record[0]["score"], order, record))
    candidates.sort(key=lambda x: x[:2], reverse=True)
    return [x[2] for x in candidates[:TOP]], dict(seen=seen, hits=len(candidates))


def tree(repo, rev, terms):
    # Read one literal matching line per hit. Select at most two lines per
    # path. Recover two surrounding lines on each side in a separate read.
    args = [
        "git",
        "-C",
        repo,
        "grep",
        "--threads=1",
        "--no-textconv",
        "--no-color",
        "-n",
        "-F",
        "-i",
        "-I",
        "-z",
    ]
    for q in terms:
        args += ["-e", q]
    p = subprocess.run(
        [*args, rev, "--"], capture_output=True, env={**ENV, "LC_ALL": "C"}, timeout=120
    )
    diagnostics = [
        s
        for s in p.stderr.splitlines()
        if b"confstr() failed" not in s or b"DARWIN_USER_TEMP_DIR" not in s
    ]
    if p.returncode == 1:
        assert not p.stdout and not diagnostics
        return [], dict(hits=0, wide=0, files=0)
    if p.returncode or diagnostics:
        raise ValueError(diagnostics[:2])
    found = []
    wide = 0
    for raw in p.stdout.split(b"\n"):
        if not raw:
            continue
        head, num, s = raw.split(b"\0", 2)
        path = head.decode("utf8")
        assert path.startswith(rev + ":")
        if len(s) > 4000:
            wide += 1
            continue
        r = rank(s.decode("utf8", "replace"), terms)
        if r[0]:
            found.append((-r[0], -r[1], path[len(rev) + 1 :], int(num)))
    chosen = []
    usage = Counter()
    for _, _, f, i in sorted(found):
        if usage[f] >= 2 or any(f == k and abs(i - j) <= 4 for k, j in chosen):
            continue
        chosen.append((f, i))
        usage[f] += 1
        if len(chosen) >= TOP:
            break
    out = []
    for f, i in chosen:
        assert "\n" not in f
        full = git(repo, "cat-file", "blob", rev + ":" + f).decode("utf8", "replace").split("\n")
        view = []
        for n in range(max(1, i - 2), min(len(full), i + 2) + 1):
            s = " ".join(scrub(full[n - 1]).split())
            if len(s) > 320:
                offset = min((v for q in terms if (v := s.lower().find(q)) >= 0), default=0)
                j = max(0, offset - 110)
                s = ("…" if j else "") + s[j : j + 320] + "…"
            view.append([n, s])
        out.append(displayed(scrub(f), "tree", view, terms, dict(center=i)))
    return out, dict(hits=len(found), wide=wide, files=len({v[2] for v in found}))


def local(docs, terms, must=()):
    rows = []
    for target, kind, text in docs:
        for b in chunks(scrub(text)):
            rows.append(displayed(target, kind, b, terms))
    total = sum(a["chars"] for a, b in rows)
    indices = list(range(len(rows)))
    if total > LIMIT:
        first = []
        for key in must:
            options = [v for v in indices if rows[v][0]["target"] == key]
            if options:
                first.append(options[0])
        indices.sort(key=lambda i: (i in first, rows[i][0]["score"]), reverse=True)
        seen = 0
        use = []
        for i in indices:
            size = rows[i][0]["chars"]
            if seen + size <= LIMIT:
                use.append(i)
                seen += size
        indices = sorted(use)
    return [rows[i] for i in indices], dict(total=total, sections=len(rows))


def patch(repo, parent, rev):
    def diff(*options):
        return git(
            repo,
            "diff",
            "--no-renames",
            "--no-textconv",
            "--no-ext-diff",
            "--no-color",
            *options,
            parent,
            rev,
            "--",
        )

    paths = diff("--name-only", "-z").decode().split("\0")[:-1]
    text = diff("-U3").decode("utf8", "replace")
    return [scrub(f) for f in paths], text


def primary(repo, x, messages, events, texts):
    rev = x["landing"]
    pos = x["position"]
    assert messages[pos][0] == rev
    search = [v.lower() for v in x["terms"]]

    def event(i):
        f = events[i - 1]
        return i, f["kind"], texts[i - 1]

    if x["source"] == "conversation":
        source = event(x["event"])[2]
    else:
        source = clean(messages[pos][2])
    assert sha(source) == x["sha"]
    result = {}
    result["o"] = (
        [
            displayed(
                x["event"],
                "report",
                read_windows(dict(sha=x["sha"], length=len(source)), source, [[0, len(source)]]),
                search,
            )
        ],
        {},
    )
    files, delta = patch(repo, x["parent"], rev)
    result["p"] = local([(rev, "patch", delta)], search, [rev])
    if x["task"]:
        result["m"] = local([(rev, "commit", messages[pos][2])], search, [rev])
        must = [
            i
            for i in x["other"]
            if events[i - 1]["kind"] in ("pr", "issue") or abs(x["event"] - i) == 1
        ]
        result["t"] = local([event(i) for i in x["other"]], search, must)
    result["a"] = archive(
        ((v, "commit", i, s) for i, (v, d, s) in enumerate(messages[:pos]) if d <= x["cut"]), search
    )
    result["b"] = archive(
        (
            (e["event"], e["kind"], (e["at"], e["event"]), texts[e["event"] - 1])
            for e in events
            if e["task"] != x["task"]
            and e["task"].rsplit("-", 1)[0].replace("__", "/") == x["project"]
            and e["at"] <= x["cut"]
        ),
        search,
    )
    result["f"] = tree(repo, rev, search)
    return result, files


def future(repo, x, messages):
    search = [v.lower() for v in x["terms"]]
    result = {
        "l": archive(
            ((v, "commit", i, s) for i, (v, d, s) in enumerate(messages) if i > x["position"]),
            search,
        ),
        "z": tree(repo, x["tip"], search),
    }
    return result, []


def build(root, late=False, check=0):
    table, events, hs = frame()
    stage = "later" if late else "landing"
    if late:
        assert (FOLDER / "channel-landing.tsv").exists() and len(
            (FOLDER / "channel-landing.tsv").read_text().splitlines()
        ) == 92
    repos = {n: m for n, m, _ in repositories(RAW)}
    texts = [json.loads(s) for s in (root / "questions/bodies.jsonl").read_text().splitlines()]
    assert len(events) == len(texts) and all(sha(t) == e["scrubbed"] for e, t in zip(events, texts))
    out = root / "questions" / "channels" / stage
    out.mkdir(parents=True, exist_ok=True)
    release = []
    if check:
        table = [x for x in table if x["n"] == check]
    for project, seq in itertools.groupby(
        sorted(table, key=lambda r: r["project"]), key=lambda r: r["project"]
    ):
        h = hs[project]
        repo = repos[project]
        msgs = list(entries(repo, h["tip"]))
        assert [[k, t] for k, t, _ in msgs] == [r[:2] for r in h["events"]]
        for x in seq:
            groups, files = future(repo, x, msgs) if late else primary(repo, x, msgs, events, texts)
            receipt = dict(n=x["n"], claim=x["target"], files=files, groups={})
            display = {}
            for label, (records, meta) in groups.items():
                receipt["groups"][label] = dict(**meta, view=[])
                for j, (data, text) in enumerate(records, 1):
                    receipt["groups"][label]["view"].append(data)
                    display[label + str(j)] = text
            lines(out / (str(x["n"]) + ".jsonl"), [receipt, display])
            release.append(receipt)
            print(
                stage,
                x["n"],
                len(release),
                sum(v["chars"] for d in receipt["groups"].values() for v in d["view"]),
                flush=True,
            )
    if not check:
        lines(P / ("channel-" + stage + ".jsonl"), sorted(release, key=lambda a: a["n"]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--late", action="store_true")
    p.add_argument("--check", type=int, default=0)
    arg = p.parse_args()
    build(arg.root, arg.late, arg.check)
