"""Find name choices that first appear beyond the dated assignment boundary."""

import argparse
import ast
import io
import json
import re
import subprocess
import tempfile
import tokenize
import warnings
from collections import Counter, defaultdict
from pathlib import Path

from field_lab.history import ENV, git
from replay_lab.session import archive, at_assignment
from replay_lab.sources import RAW
from replay_lab.timeline import load

from .effects import DEST, bundle, lines_of
from .packets import SPAN
from .real import population
from .score import lines
from .survival import change

IDENTIFIER = re.compile(r"[A-Za-z][A-Za-z_0-9]{3,}$")


def sections(text):
    for s in re.split("(?m)(?=^diff --git )", text):
        if not s.strip():
            continue
        m = re.match(r"diff --git a/(.*?) b/(.*)\n", s)
        if not m or m[1] != m[2]:
            raise ValueError("Unsupported rename")
        name = m[1]
        if not name.endswith(".py") or "+++ /dev/null" in s.splitlines():
            continue
        if Path(name).is_absolute() or ".." in Path(name).parts or name.startswith(".git"):
            raise ValueError("Bad path")
        yield name, s


def added(section):
    active = None
    for line in section.splitlines():
        h = SPAN.match(line)
        if h:
            active = int(h[3])
        elif active is not None:
            if line.startswith("+"):
                yield active
            if line.startswith((" ", "+")):
                active += 1


def inspect(source, modified, prod):
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        tree = ast.parse(source)
    names = set()
    for node in ast.walk(tree):
        if getattr(node, "lineno", None) not in modified:
            continue
        name = None
        if prod:
            if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
                name = node.name
            elif isinstance(node, ast.arg):
                name = node.arg
            elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Store):
                name = node.id
            elif isinstance(node, ast.Attribute) and isinstance(node.ctx, ast.Store):
                name = node.attr
            elif isinstance(node, ast.alias):
                name = node.asname or node.name.split(".")[0]
        elif isinstance(node, ast.Attribute):
            name = node.attr
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            name = node.id
        elif isinstance(node, ast.keyword):
            name = node.arg
        elif isinstance(node, ast.alias):
            name = node.name
        if name and IDENTIFIER.fullmatch(name):
            names.add(name)
    return names


def selection(item):
    spec = item["spec"]
    result = []
    for key in ("patch", "test_patch"):
        words = {}
        prod = key == "patch"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            for name, section in sections(spec[key]):
                target = root / name
                if "--- /dev/null" not in section.splitlines():
                    body = git(item["mirror"], "show", item["meta"]["base"] + ":" + name)
                    target.parent.mkdir(parents=True, exist_ok=True)
                    target.write_bytes(body)
                if not change(root, section, False):
                    raise ValueError("Reference patch no longer applies")
                words[name] = inspect(target.read_text(), set(added(section)), prod)
        result.append(words)
    a, b = result
    return sorted(set().union(*a.values()) & set().union(*b.values()))


def issued(item, earlier):
    row = item["meta"]
    name = row["repo"].replace("/", "__")
    events = json.loads((RAW / "events" / (name + ".json")).read_text())
    files, _ = archive(earlier, events, at_assignment(row))
    return "\n".join(files.values()).lower()


def checkout(item, words):
    if not words:
        return []
    repo = item["mirror"]
    base = item["meta"]["base"]
    paths = git(repo, "ls-tree", "-rz", "--name-only", base).lower()
    absent = []
    for name in words:
        if name.lower().encode() in paths:
            continue
        p = subprocess.run(
            [
                "git",
                "grep",
                "--threads=1",
                "--no-textconv",
                "-a",
                "-F",
                "-i",
                "-q",
                "-e",
                name,
                base,
                "--",
            ],
            cwd=repo,
            env=dict(ENV, LC_ALL="C"),
            capture_output=True,
            timeout=75,
        )
        if p.returncode == 1:
            absent.append(name)
        elif p.returncode:
            raise ValueError(p.stderr[:300])
    return absent


def collect(items):
    projects = bundle(load(RAW), lambda r: r["repo"])
    records = []
    for k, item in items.items():
        repo = item["meta"]["repo"]
        error = ""
        try:
            selected = selection(item)
        except (SyntaxError, UnicodeError) as exc:
            error = type(exc).__name__
            selected = []
        corpus = issued(item, projects[repo]) if selected else ""
        dated = [word for word in selected if word.lower() not in corpus]
        current = checkout(item, dated)
        records.append(
            dict(
                id=k,
                project=repo,
                base=item["meta"]["base"],
                parse_error=error,
                matched=selected,
                absent_docs=dated,
                absent_current=current,
            )
        )
    return records


def substitute(source, names):
    mapping = {word: "alternate_" + word for word in names}
    tokens = list(tokenize.generate_tokens(io.StringIO(source).readline))
    if any(t.type == tokenize.NAME and t.string in mapping.values() for t in tokens):
        raise ValueError("Replacement collides")
    # Work in reverse to preserve the original offsets and all comments, blank lines and strings.
    text = source.splitlines(keepends=True)
    changed = Counter()
    for t in reversed(tokens):
        if t.type == tokenize.NAME and t.string in mapping:
            y, x = t.start
            assert y == t.end[0]
            line = text[y - 1]
            assert line[x : t.end[1]] == t.string
            text[y - 1] = line[:x] + mapping[t.string] + line[t.end[1] :]
            changed[t.string] += 1
    return "".join(text), changed


def history(repo, rows):
    """Match each candidate against every earlier reachable object in its own history."""
    if git(repo, "rev-parse", "--is-shallow-repository").strip() != b"false":
        raise ValueError("Shallow mirror")
    byname = defaultdict(int)
    seen = defaultdict(int)
    for n, r in enumerate(rows):
        marker = 1 << n
        r["earlier_occurrences"] = {}
        if r["absent_current"]:
            for token in r["absent_current"]:
                byname[token] |= marker
            ids = git(repo, "rev-list", "--objects", "--no-object-names", r["base"]).splitlines()
            assert r["base"].encode() in ids
            for oid in ids:
                seen[oid] |= marker
            r["total_objects"] = len(ids)
    if not byname:
        return
    print(rows[0]["project"], len(byname), "terms", len(seen), "objects", flush=True)
    encoded = {word: word.lower().encode() for word in byname}
    with tempfile.TemporaryFile() as commands:
        commands.writelines(s + b"\n" for s in seen)
        commands.seek(0)
        with subprocess.Popen(
            ["git", "cat-file", "--batch"],
            cwd=repo,
            env=ENV,
            stdin=commands,
            stdout=subprocess.PIPE,
        ) as proc:
            for oid, mask in seen.items():
                sha, kind, length = proc.stdout.readline().split()
                assert sha == oid and kind in {b"blob", b"tree", b"commit"}
                content = proc.stdout.read(int(length))
                assert proc.stdout.read(1) == b"\n"
                if kind == b"tree":
                    # Each uncompressed tree entry is a mode, a filename and a raw object ID.
                    paths = []
                    off = 0
                    while off < len(content):
                        end = content.index(b"\0", off)
                        paths.append(content[off:end].split(b" ", 1)[1])
                        off = end + 21
                    assert off == len(content)
                    content = b"\0".join(paths)
                elif kind == b"commit":
                    content = content.partition(b"\n\n")[2]
                lower = content.lower()
                for word, term in encoded.items():
                    active = mask & byname[word]
                    if active and term in lower:
                        for i, r in enumerate(rows):
                            if active & (1 << i):
                                r["earlier_occurrences"][word] = dict(
                                    sha=oid.decode(), kind=kind.decode()
                                )
                        byname[word] &= ~active
            assert proc.wait(timeout=60) == 0


def main(phase):
    items = population()
    if phase == "collect":
        rows = collect(items)
        lines(DEST / "interfaces.jsonl", rows)
    else:
        rows = lines_of("interfaces")
        assert [v["id"] for v in rows] == list(items)
        for project, records in bundle(rows, lambda r: r["project"]).items():
            history(items[records[0]["id"]]["mirror"], records)
        for r in rows:
            r["absent"] = sorted(set(r["absent_current"]) - r["earlier_occurrences"].keys())
        lines(DEST / "interface-history.jsonl", rows)
    for key in ("parse_error", "matched", "absent_docs", "absent_current", "absent"):
        if key in rows[0]:
            print(key, sum(bool(r[key]) for r in rows), sum(len(r[key]) for r in rows))


def check():
    body = 'def hello(value):\n    return "value", value.xxxx, a(value=value) # hello\n'
    assert inspect(body, {1}, True) == {"hello", "value"}
    assert inspect(body, {2}, False) == {"value", "xxxx"}
    cooked, n = substitute(body, ["hello", "value"])
    assert n == {"hello": 1, "value": 4} and '"value"' in cooked and cooked.endswith("# hello\n")
    assert list(added("@@ -3,2 +3,2 @@\n a\n-b\n+c\n")) == [4]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("phase", choices=["collect", "history", "check"])
    args = p.parse_args()
    check()
    if args.phase != "check":
        main(args.phase)
