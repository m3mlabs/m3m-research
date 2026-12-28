"""Use A's fixed repository tests on the reader submissions following actual writers."""

import argparse
from pathlib import Path

from . import release_check
from .collect import sha, write
from .continuity import FRAME, inventory
from .effects import DEST, data
from .history import digest
from .score import get, integrity, table


def inspect(c, d, r, check, save=True):
    assert integrity(d)["hashes"]["source.json"] == r["submission_hash"]
    assert get(d / "request.json")["id"] == r["id"] == c["id"]
    edit = get(d / "source.json")
    source = release_check.restore(c, edit)
    head = dict(
        id=r["id"],
        arm=r["arm"],
        restored=digest(source),
        test_hash=digest(release_check.original(c)),
        modified=int(edit != source),
        runner=sha(Path(release_check.__file__)),
        wrapper=sha(Path(__file__)),
        receipt=r["submission_hash"],
    )
    assert all(head[key] == check[key] for key in ("test_hash", "runner"))
    target = d / "continuity-gate.json"
    if not save or not target.exists():
        first, second = release_check.check(source), release_check.check(source)
        result = dict(**head, **first, **{"repeat_" + k: v for k, v in second.items()})
        if not save:
            return result
        write(target, result)
    result = get(target)
    assert all(result[k] == v for k, v in head.items())
    return result


def build(root):
    sessions = {(r["id"], r["arm"]): r for r in data("continuity-sessions")}
    reference = {r["id"]: r for r in data("original-checks")}
    probes = []
    for record, a, folder in inventory(root / "continuity"):
        k = record["id"]
        r = sessions.pop((k, a))
        probes.append(inspect(FRAME[k], folder, r, reference[k]))
    assert not sessions and probes
    table(DEST / "continuity-gates.csv", probes)
    print("Repository checks repeated on", len(probes), "K+ readers")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", type=Path, required=True)
    build(ap.parse_args().root)
