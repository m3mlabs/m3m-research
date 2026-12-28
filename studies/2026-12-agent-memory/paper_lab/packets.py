"""Privileged edit localization with pre-opening code and a historical-only writer."""

import argparse
import collections
import datetime
import hashlib
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random

from field_lab.history import git
from log_lab.archive import rank
from replay_lab.session import archive, at_assignment, fingerprint
from replay_lab.sources import RAW
from replay_lab.timeline import load

from .design import ROOT
from .real import population

MODEL = "Qwen4-35B-A3B-4bit"
ORDER = 98366291
SPAN = re.compile(r"^@@ -([0-9]+)(?:,([0-9]+))? \+([0-9]+)(?:,([0-9]+))? @@")
LINE = re.compile(r"^([0-9a-f]{40}) (\d+) (\d+)(?: \d+)?$")
DANGER = re.compile(r"<\|[^<>\s]{1,80}\|>|</?(?:think|tool_call)>")
ARMS = ("archive", "source", "summary")


def clean(body):
    return DANGER.sub("[reserved token]", body).replace("\x00", "")


def tag(text):
    return hashlib.sha256(text.encode()).hexdigest()


def tokenizer(folder):
    os.environ.update(HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false")
    from transformers import AutoTokenizer

    return AutoTokenizer.from_pretrained(str(folder), local_files_only=True, trust_remote_code=False)


def clip(tok, body, n, tail=0):
    ids = tok.encode(clean(body), add_special_tokens=False)
    if len(ids) <= n:
        return clean(body)
    return tok.decode(ids[: n - tail - 6]) + "\n[…]\n" + (tok.decode(ids[-tail:]) if tail else "")


def coordinates(t, patch):
    """Discard new-side coordinates and all patch text before building reader context."""
    places = []
    filename = None
    for line in patch.splitlines():
        if line.startswith("diff --git "):
            filename = None
        if line.startswith("--- a/"):
            filename = line[6:]
        if (
            filename
            and filename in t["paths"]
            and filename.endswith(".py")
            and filename not in t["test_paths"]
        ):
            m = SPAN.match(line)
            if m:
                start = int(m[1])
                old = int(m[2] or 1)
                center = max(1, start + (max(old, 1) - 1) // 2)
                if (filename, center) not in places:
                    places.append((filename, center))
    if not places:
        raise ValueError(t["id"])
    return places


def text_lines(repo, rev, path):
    if Path(path).is_absolute() or ".." in Path(path).parts or not re.fullmatch(r"[\w./-]+\.py", path):
        raise ValueError("Unsafe location")
    return git(repo, "show", rev + ":" + path).decode().splitlines(keepends=True)


def attribution(repo, t, name, center, end):
    start, stop = max(1, center - 21), min(end, center + 21)
    rev = t["base"]
    raw = git(
        repo, "blame", "--first-parent", "--line-porcelain", "-L", f"{start},{stop}", rev, "--", name
    )
    groups = collections.defaultdict(list)
    for line in raw.decode(errors="replace").splitlines():
        if m := LINE.match(line):
            commit, prior, now = m[1], int(m[2]), int(m[3])
        if line.startswith("committer-time "):
            at = int(line.split()[1])
        if line.startswith("filename "):
            historical = line[9:]
        if line.startswith("\t") and line.strip() and not line.strip().startswith("#"):
            if at < t["created"] and re.fullmatch(r"[\w./-]+\.py", historical):
                groups[commit, historical, at].append((abs(center - now), prior, now))
    if not groups:
        return None

    def weight(key):
        confidence = sum(1 / (3 + v[0]) for v in groups[key])
        return (-confidence, -key[-1], key[0])

    chosen = min(groups, key=weight)
    commit, historical, at = chosen
    _, then, here = min(groups[chosen])
    return dict(
        rev=commit,
        name=historical,
        at=at,
        then=then,
        here=here,
        path=name,
        center=center,
        first=start,
        last=stop,
        attributed=len(groups[chosen]),
    )


def document(repo, attr):
    """Never pass a later location or issue to the author."""
    rev, name, then = attr["rev"], attr["name"], attr["then"]
    if ".." in Path(name).parts or Path(name).is_absolute():
        raise ValueError("Bad prior path")
    desc = git(repo, "show", "-s", "--format=%B", rev).decode(errors="replace").strip()
    parents = git(repo, "show", "-s", "--format=%P", rev).decode().split()
    if parents:
        diff = git(
            repo,
            "diff",
            "--no-ext-diff",
            "--no-textconv",
            "--no-renames",
            "-U6",
            parents[0],
            rev,
            "--",
            name,
        )
    else:
        diff = git(repo, "show", "--format=", "-U6", rev, "--", name)
    hunks = []
    for line in diff.decode(errors="replace").splitlines():
        if m := SPAN.match(line):
            hunks.append((int(m[3]), int(m[4] or 1), [line]))
        elif hunks:
            hunks[-1][-1].append(line)
    focused = [row for row in hunks if row[0] <= then < row[0] + row[1]]
    if not focused:
        return None
    start, width, lines = focused[0]
    pos = start - 1
    location = 0
    for i, line in enumerate(lines[1:], 1):
        if line.startswith((" ", "+")):
            pos += 1
        if pos == then:
            location = i
            break
    # A large initial import can span thousands of lines.
    segment = "\n".join(lines[max(1, location - 22) : location + 30])
    return dict(
        rev=rev,
        name=name,
        date=datetime.datetime.fromtimestamp(attr["at"], datetime.UTC).date().isoformat(),
        message=desc,
        body=segment,
        start=start,
        width=width,
    )


def grounded(tok, doc):
    title = f"{doc['date']} · {doc['rev'][:10]} · {doc['name']}"
    message = clip(tok, doc["message"], 205)
    quote = clip(tok, doc["body"], 240, tail=80)
    return clip(tok, title + "\n" + message + "\n" + quote, 460)


def window(tok, repo, rev, locations, limit=3090):
    files = {}
    for name, _ in locations[:8]:
        if name not in files:
            files[name] = text_lines(repo, rev, name)
    choices = collections.defaultdict(set)
    costs = {}
    budget = limit
    for radius in range(141):
        for name, center in locations[:8]:
            data = files[name]
            for j in [center] if not radius else [center - radius, center + radius]:
                if j < 1 or j > len(data) or j in choices[name]:
                    continue
                line = f"{j}|" + clean(data[j - 1].rstrip("\r\n")) + "\n"
                if (name, j) not in costs:
                    costs[name, j] = len(tok.encode(line, add_special_tokens=False))
                cost = costs[name, j]
                if cost + 8 <= budget:
                    choices[name].add(j)
                    budget -= cost
        if budget < 10:
            break
    pieces = []
    allowed = {}
    for name, ids in choices.items():
        if not ids:
            continue
        allowed[name] = sorted(ids)
        pieces.append("\nFile " + name)
        prev = 0
        for j in sorted(ids):
            if j != prev + 1:
                pieces.append("[…]")
            pieces.append(f"{j}|" + clean(files[name][j - 1].rstrip("\r\n")))
            prev = j
    if not pieces:
        raise ValueError("No supplied code")
    return "\n".join(pieces), allowed


def build_one(item, events, rows, tok):
    t = item["meta"]
    repo = item["mirror"]
    slots = coordinates(t, item["spec"]["patch"])
    local, allowed = window(tok, repo, t["base"], slots)
    attr = doc = None
    for name, center in slots[:8]:
        if center not in allowed.get(name, []):
            continue
        candidate = attribution(repo, t, name, center, len(text_lines(repo, t["base"], name)))
        if candidate and (prior := document(repo, candidate)):
            attr, doc = candidate, prior
            break
    files, prior = archive(rows, events, at_assignment(t))
    issue = next(a for a in events[t["id"]] if a["kind"] == "issue")
    body = issue["title"] + "\n" + issue["body"]
    docs = {p: v for p, v in files.items() if p.startswith("worklog/")}
    hits = rank(body, docs)[:2] if docs else []
    search = []
    for key, _ in hits:
        # Keep source ID. Strip repeated URL headers to spend the allowance on content.
        text = "\n".join(
            line for line in docs[key].splitlines()[3:] if not line.startswith("https://github.com/")
        )
        search.append(key[8:18] + " " + clip(tok, text, 210))
    task = clip(tok, body, 1030, tail=195)
    source = grounded(tok, doc) if doc else ""
    archive_text = "\n".join(search)
    return dict(
        id=t["id"],
        project=t["repo"],
        base=t["base"],
        payload=task,
        code=local,
        allowed=allowed,
        archive=archive_text,
        source=source,
        origin=tag(source),
        hits=[p for p, _ in hits],
        prior=len(prior),
        attribution=attr,
        opened=t["created"],
        fingerprint=fingerprint(files),
        locations=slots,
    )


def schedule(keys):
    order = Random(ORDER)
    rows = []
    names = sorted(keys)
    order.shuffle(names)
    for copy in range(2):
        for name in names:
            arms = list(ARMS)
            order.shuffle(arms)
            seed = order.randrange(2**31)
            rows.append(dict(id=name, seed=seed, copy=copy, arms=arms))
    return rows


def prepare(folder, out):
    tok = tokenizer(folder)
    all_tasks = population()
    repos = {item["meta"]["repo"] for item in all_tasks.values()}
    events = {
        r: json.loads((RAW / "events" / (r.replace("/", "__") + ".json")).read_text()) for r in repos
    }
    groups = collections.defaultdict(list)
    for row in load(RAW):
        if row["repo"] in repos:
            groups[row["repo"]].append(row)
    dest = out / "packets"
    dest.mkdir(exist_ok=True, parents=True)

    def make(key):
        item = all_tasks[key]
        repo = item["meta"]["repo"]
        d = build_one(item, events[repo], groups[repo], tok)
        contents = json.dumps(d, sort_keys=True, ensure_ascii=False)
        (dest / (key + ".json")).write_text(contents)
        summary = {
            k: v for k, v in d.items() if k not in ("payload", "code", "archive", "allowed", "source")
        }
        return dict(**summary, sha256=tag(contents), lines=sum(len(x) for x in d["allowed"].values()))

    with ThreadPoolExecutor(3) as pool:
        results = list(pool.map(make, all_tasks))
    meta = dict(cases=results, queue=schedule(all_tasks))
    txt = json.dumps(meta, sort_keys=True, ensure_ascii=False, separators=(",", ":")) + "\n"
    path = ROOT / "paper/public.json"
    if path.exists():
        if txt != path.read_text():
            raise ValueError("Changed public packets")
    else:
        path.write_text(txt)
    print(
        len(results),
        "cases",
        len({r["origin"] for r in results}),
        "writer origins",
        sum(r["attribution"] is None for r in results),
        "missing",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    prepare(a.model, a.out)
