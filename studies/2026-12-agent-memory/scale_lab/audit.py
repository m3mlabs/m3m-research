"""Verify the earlier nonblank line for every sampled leg, without following renames."""

import argparse
from collections import Counter
from pathlib import Path

from field_lab.history import git
from native_lab.bundle import require

from .pool import ROOT, load


def legs(items):
    seen = set()
    for r in items:
        if not r["prior"]:
            continue
        for at, n, origin in (
            (r["commit"], r["line"], r["prior"]),
            (r["prior"], r["old_line"], r["older"]),
        ):
            if origin:
                token = (r["project"], at, r["witness"], n, origin)
                if token not in seen:
                    yield token
                    seen.add(token)


def verify(source):
    checked = Counter()
    for name, at, path, n, expected in legs(load()):
        data = git(
            source / (name + ".git"),
            "blame",
            "--first-parent",
            "--no-follow",
            "--porcelain",
            "-L",
            f"{n},{n}",
            at + "^1",
            "--",
            path,
        )
        who = data.split()[0].decode()
        require(
            who == expected and data.split(b"\n")[-2].strip(),
            f"Check {name} {at} {path}:{n} {who} vs {expected}",
        )
        checked[name] += 1
    return checked


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, default=ROOT / ".cache/public")
    counts = verify(p.parse_args().source)
    print(counts.total(), "distinct earlier lines checked", dict(counts))
