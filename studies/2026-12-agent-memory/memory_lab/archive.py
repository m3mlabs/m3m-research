"""Make an isolated historical source corpus from a local Git checkout.

The agent sees selected text files and point-in-time records, never Git objects,
the evaluator, today's stores, supplied credentials or external interfaces.
"""

from __future__ import annotations

import argparse
import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from .run import save

BEFORE = "be86c138990b3b30015becf8b349d57ea729c2d5"
REVIEW = "8d982606e84831be137c8a009687fa9ae41dbaa1"
CHANGE = "f886b16605718d712cb78b9acad4e5772393c751"

ROOTS = ("src", "crates", "docs", "tests")
SAFE_PATH = re.compile(r"(?:src|crates|docs|tests)/(?:[\w-]+/)*[\w.-]+\.(?:rs|md|toml|txt)")
PATCH = re.compile(r"(?m)^@@ -\d+(?:,\d+)? \+\d+(?:,\d+)? @@.*\n")
TRAILER = re.compile(r"(?im)^(?:Signed-off-by|Co-authored-by|[Rr]efs?|[Cc]loses|[Ff]ixes)[ :#].*$")


def git(repo, *args, input=None):
    return subprocess.run(
        ["git", "-C", str(repo), "--no-replace-objects", *args],
        input=input,
        check=True,
        capture_output=True,
        timeout=120,
    ).stdout


def tree(repo, revision):
    if not re.fullmatch("[0-9a-f]{40}", revision):
        raise ValueError("Use a pinned commit")
    raw = git(repo, "ls-tree", "-rz", revision, "--", *ROOTS)
    paths = {}
    for item in raw.split(b"\0"):
        if not item:
            continue
        info, name = item.split(b"\t", 1)
        mode, kind, oid = info.split(b" ")
        path = name.decode()
        if mode not in (b"100644", b"100755") or kind != b"blob" or not SAFE_PATH.fullmatch(path):
            continue
        paths[path] = oid
    contents = git(repo, "cat-file", "--batch", input=b"".join(oid + b"\n" for oid in paths.values()))
    files = {}
    pos = 0
    for path, oid in paths.items():
        nl = contents.index(b"\n", pos)
        actual, kind, nbytes = contents[pos:nl].split()
        if actual != oid or kind != b"blob":
            raise ValueError(f"Unexpected Git object for {path}")
        size = int(nbytes)
        data = contents[nl + 1 : nl + 1 + size]
        pos = nl + size + 2
        if len(data) == size and b"\0" not in data:
            files[path] = data.decode()
    return files


def record(sha, subject, body):
    # Use short contiguous paragraphs available with the original patch.
    # Omit attribution, trailers and addresses. No future labels enter the text.
    body = TRAILER.split(body)[0].strip()
    paras = []
    for raw in re.split(r"\n\s*\n", body):
        s = " ".join(raw.split())
        if not s or s.startswith("* ") or s == subject:
            continue
        if len(s) > 580 or len(" ".join(paras + [s])) > 660 or "@" in s:
            break
        paras.append(s)
    return f"{subject} [{sha[:10]}]\n" + "\n".join(paras) + "\n"


def candidates(repo, until, n):
    if not re.fullmatch("[0-9a-f]{40}", until):
        raise ValueError("Use a pinned history cutoff")
    data = git(
        repo,
        "log",
        "--first-parent",
        "--no-color",
        "--no-renames",
        "--no-ext-diff",
        "--no-textconv",
        "--format=%x1e%H%x1f%s%x1f%b%x1d",
        "-U0",
        "-n",
        str(n),
        until,
        "--",
        *ROOTS,
    ).decode(errors="replace")
    for part in data.split("\x1e")[1:]:
        message, _, patch = part.partition("\x1d")
        sha, subject, body = message.split("\x1f", 2)
        if not re.fullmatch(r"[0-9a-f]{40}", sha) or "@" in subject:
            continue
        yield sha, record(sha, subject, body), patch


def vocabulary(text):
    return set(re.findall(r"[a-z]{5,}", text.lower())) - {
        "where",
        "which",
        "while",
        "other",
        "their",
        "before",
        "after",
        "still",
        "instead",
        "there",
        "could",
        "would",
        "these",
        "every",
        "under",
        "about",
        "issue",
        "change",
        "changes",
        "first",
    }


def anchor(patch, text, files, index):
    """Use a distinctive surviving hunk whose terminology matches its original message."""
    terms = vocabulary(text)
    best, choice = 0, None
    for section in patch.split("diff --git ")[1:]:
        found = re.search(r"(?m)^\+\+\+ b/(\S+)$", section)
        if not found or found[1] not in files:
            continue
        path = found[1]
        if path.startswith("tests/") or path.startswith("docs/commands/"):
            continue
        if path not in index:
            lines = files[path].splitlines()
            hits = {}
            for i, line in enumerate(lines):
                key = " ".join(line.split())
                hits[key] = i if key not in hits else None
            index[path] = lines, hits
        lines, hits = index[path]
        for hunk in PATCH.split(section)[1:]:
            added = [s[1:] for s in hunk.splitlines() if s.startswith("+")]
            for i, line in enumerate(added):
                start = hits.get(" ".join(line.split()))
                if (
                    start is None
                    or not 25 <= len(line.strip()) <= 330
                    or not re.search("[a-zA-Z]{4}", line)
                ):
                    continue
                selected = [line]
                for following in added[i + 1 : i + 5]:
                    if not following.strip() or len(following) > 330:
                        break
                    selected.append(following)
                while selected:
                    last = selected[-1]
                    end = start + len(selected)
                    if re.search(r"\w", last) and lines[start:end] == selected:
                        score = len(vocabulary(" ".join(selected)) & terms)
                        if score > best:
                            choice = f"{path}:{start + 1}-{end}"
                            best = score
                        break
                    selected.pop()
    return choice


def background(repo, files, count=96):
    mems, history = [], {}
    index = {}
    for sha, text, patch in candidates(repo, BEFORE, 400):
        if len(text.partition("\n")[2]) < 130:
            continue
        link = anchor(patch, text, files, index)
        if not link:
            continue
        name = f"history/{sha[:10]}.txt"
        history[name] = text
        reason = f"Historical change {sha[:10]}. " + " ".join(text.splitlines()[1:])
        mems.append(dict(spans=[link, name], reason=reason))
        if len(mems) == count:
            return mems, history
    raise ValueError(f"Found only {len(mems)} suitable prior changes")


@dataclass
class Archive:
    before: dict
    review: dict
    later: dict
    background: list
    intervening: list

    def summary(self):
        return dict(
            before=BEFORE,
            writer=REVIEW,
            reader=CHANGE,
            intervening=self.intervening,
            records=len(self.background),
            selected_files=len(Counter(m["spans"][0].split(":")[0] for m in self.background)),
            reason_chars=sum(len(m["reason"]) for m in self.background),
            review_files=len(self.review),
            reader_files=len(self.later),
            chars=sum(len(s) for s in self.later.values()),
            paths_changed=sum(
                self.review.get(p) != self.later.get(p) for p in self.review.keys() | self.later.keys()
            ),
        )


def build(repo):
    if git(repo, "rev-parse", REVIEW + "^1").decode().strip() != BEFORE:
        raise ValueError("Mismatched historical cutoff")
    seq = (
        git(repo, "rev-list", "--first-parent", "--reverse", REVIEW + ".." + CHANGE).decode().splitlines()
    )
    if (
        len(seq) != 13
        or seq[-1] != CHANGE
        or git(repo, "rev-parse", seq[0] + "^1").decode().strip() != REVIEW
    ):
        raise ValueError("Unexpected chronology")
    before = tree(repo, BEFORE)
    mems, history = background(repo, before)
    before.update(history)

    def add(sha):
        _, s, _ = next(candidates(repo, sha, 1))
        history[f"history/{sha[:10]}.txt"] = s

    add(REVIEW)
    review = tree(repo, REVIEW) | history
    for sha in seq:
        full = git(repo, "show", "-s", "--format=%s%x1f%b", sha).decode()
        subject, body = full.split("\x1f", 1)
        history[f"history/{sha[:10]}.txt"] = record(sha, subject, body)
    later = tree(repo, CHANGE) | history
    return Archive(before, review, later, mems, seq)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("repo", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    study = build(args.repo)
    summary = study.summary()
    save(args.out, summary)
    print(summary)


if __name__ == "__main__":
    main()
