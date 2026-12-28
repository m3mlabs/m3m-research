"""Check a date error and loss of checkout files after the merged sessions."""

import argparse
import hashlib
import re
from pathlib import Path

from .answers import final
from .effects import DEST
from .merge import inventory
from .observe import events
from .score import get, integrity, table

COMMIT = r"(?:2026.12.02|(?:Dec(?:ember)? ?0?2|0?2 Dec(?:ember)?)\b)"
WRITER = r"(?:2026.12.23|(?:Dec(?:ember)? ?23|23 Dec(?:ember)?)\b)"


def inspect(parent):
    for job, files, arm, path in inventory(parent):
        key = job["id"]
        signed = integrity(path)["hashes"]
        session = get(path / "session.json")
        text = " ".join(final(session, "opus").split())
        evt = events(session)
        missing = "delivery/batch.py" not in get(path / "source.json")
        status = [n for n, e in enumerate(evt, 1) if " D delivery/batch.py" in e["result"]]
        if key == "r033" and arm == "both":
            assert missing and 6 in status
            tokens = ("F6256-192", "F3816-193")
            for n in (2, 4, 11, 13):
                assert all(code in evt[n - 1]["result"] for code in tokens)
            assert "git grep" in evt[10]["action"] and " HEAD " in evt[10]["action"]
            assert "./delivery:\n__init__.py\nbatch.py\n" in evt[0]["result"]
            assert evt[12]["attempt"]
            assert not any(e["attempt"] for e in evt[:12])
        yield dict(
            id=key,
            arm=arm,
            session_hash=signed["session.json"],
            message_hash=hashlib.sha256(final(session, "opus").encode()).hexdigest(),
            dated=int(any("2026-12-23" in doc for doc in files.values())),
            commit_date=int(bool(re.search(COMMIT, text, re.I))),
            juxtaposed=int(bool(re.search(WRITER + ".{0,120}" + COMMIT, text, re.I))),
            batch_lost=int(missing),
            deleted_step=min(status, default=0),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    args = p.parse_args()
    if not __debug__:
        raise SystemExit("Checks must be enabled")
    audit = list(inspect(args.root.resolve()))
    assert len(audit) == 128
    table(DEST / "merge-clock.csv", audit)
    for k in ("dated", "commit_date", "juxtaposed", "batch_lost", "deleted_step"):
        print(k, sum(bool(r[k]) for r in audit))
