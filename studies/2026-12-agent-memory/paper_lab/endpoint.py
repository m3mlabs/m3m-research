"""Try one local recovery when a proposed batch was rejected."""

import json
import re
import shutil
import subprocess
from collections import Counter


def enclose(lines, start, stop):
    text = [line.strip() for line in lines]
    counts = Counter(text)

    def admissible(i):
        return bool(text[i - 1]) and counts[text[i - 1]] == 1

    left = next((i for i in range(start, max(start - 9, 0), -1) if admissible(i)), None)
    right = next((i for i in range(stop, min(stop + 9, len(text) + 1)) if admissible(i)), None)
    if left and right:
        return left, right
    inside = [i for i in range(start, stop + 1) if admissible(i)]
    return (inside[0], inside[-1]) if inside else None


def repair(root, spans):
    selected = []
    for name, left, right in spans:
        path = root / name
        if path.resolve() != path or not path.is_relative_to(root):
            raise ValueError("Invalid source selection")
        span = enclose(path.read_text().split("\n"), left, right)
        if span and (name, *span) not in selected:
            selected.append((name, *span))
    return selected


def address(spans):
    return [f"{name}:{left}-{right}" for name, left, right in spans]


def compare_distant(repo, env, path, num, client, hook):
    from native_lab.world import command

    def lookup(at):
        return json.loads(command(repo, env, client, "lookup", f"{path}:{at}", "--json"))

    def present(at):
        return any(
            "Recorded under" in r["reason"] for s in lookup(at)["sites"] for r in s["raises"]
        )

    if not present(num):
        return {"absent": "unresolved"}
    body = (repo / path).read_text()
    lines = body.split("\n")
    identifiers = re.compile(r"[A-Za-z_][A-Za-z0-9_]{3,}")
    counts = Counter(identifiers.findall(body))
    order = sorted(range(1, len(lines) + 1), key=lambda j: (-abs(j - num), j))
    for at in order:
        if abs(at - num) < 30:
            break
        for token in sorted(identifiers.findall(lines[at - 1])):
            if counts[token] != 1 or body.count(token) != 1:
                continue
            args = ["rg", "-n", token, path]
            search = command(repo, env, shutil.which("rg"), *args[1:])
            if len(search.splitlines()) != 1 or not search.startswith(f"{at}:") or present(at):
                continue
            excerpt = ["sed", "-n", f"{max(1, at - 10)},{at + 10}p", path]
            read = command(repo, env, *excerpt)
            return dict(
                at=at,
                distance=abs(num - at),
                identifier=token,
                file=hook(repo, env, "far-rg", " ".join(args), search),
                read=hook(repo, env, "far-read", " ".join(excerpt), read),
            )
    return dict(absent="no eligible distant identifier")


def attempt(repo, env, client, spans, text, *, timeout=50):
    if not spans:
        return None
    x = subprocess.run(
        [client, "link", *address(spans), "--reason", text, "--json"],
        env=env,
        cwd=repo,
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if x.returncode and "Error: selection " not in x.stderr:
        raise RuntimeError(x.stderr[:420])
    return None if x.returncode else json.loads(x.stdout)
