"""Change only the earlier linked notes on the eight known misses. See first-hit.md."""

import argparse
from pathlib import Path
from unittest.mock import patch

from .batching import DOCS, EXTRA, result, send
from .collect import sha, write
from .design import plan
from .effects import DEST, data
from .handoff import previous
from .history import SCHEMA, archive, background, reasons
from .observe import events, normalized
from .score import get, lines
from .workspace import CLI, lookup, setup

SETS = dict(full=[0, 1, 2, 3], one=[2, 3], two=[0, 1, 3], zero=[3])
ADMIN = "docs/admin.txt"
READ = [
    SCHEMA,
    "delivery/batch.py",
    "delivery/preview.py",
    "delivery/__init__.py",
    "tests/test_delivery.py",
]
PREFIXES = [["README.txt", DOCS], EXTRA[:2] + [DOCS], ["README.txt", DOCS, "accounts.csv"]]


def extract(session, base):
    path = previous(base / session["id"] / "current") / "session.json"
    assert sha(path) == session["session_hash"]
    for step in events(get(path)):
        if step["failed"] or step["truncated"] or step["tool"] != "Bash":
            continue
        msg = normalized(step["hook"])
        cmd = normalized(step["action"])
        if SCHEMA not in cmd or DOCS not in cmd or "no room in this call" not in msg:
            continue
        for words in PREFIXES:
            name = words + READ
            if cmd.replace("; cat ", " ").startswith("cat " + " ".join(name)):
                fixture = next(c for c in plan() if c["id"] == session["id"])
                assert [
                    i for i, (_, text) in enumerate(background(fixture)) if normalized(text) in msg
                ] == [2]
                return name
        raise AssertionError("Unexpected leading file sequence")
    raise AssertionError("Missing grouped read")


def orders(prefix):
    return dict(
        prior=[ADMIN, SCHEMA],
        reversed=[SCHEMA, ADMIN],
        vacant=EXTRA[:2]
        + ["docs/desk-transfer.txt", "docs/release.txt", "delivery/batch.py", SCHEMA],
        fourth=EXTRA[:3] + [SCHEMA] + EXTRA[3:],
        observed=prefix,
    )


def replay(c, session, variant, prefix):
    bg = background(c)
    subset = [bg[j] for j in SETS[variant]]
    output = []
    with (
        patch("paper_lab.workspace.background", return_value=subset),
        setup(c, "current", archive(c)) as w,
    ):
        assert w.head == session["head"]
        assert sorted(x["reason"] for x in lookup(w)) == sorted(reasons(c, 1))
        for adapter in ("claude-code", "codex"):
            for name, cmd in orders(prefix).items():
                uid = "-".join(("first", c["id"], variant, adapter, name))
                assert not result(c, 1, send(w, adapter, uid))["matches"]
                checks = [result(c, 1, send(w, adapter, uid, cmd)) for _ in range(5)]
                output.append(dict(adapter=adapter, name=name, cmd=cmd, checks=checks))
    return dict(
        id=c["id"], variant=variant, order=prefix, head=w.head, cli=sha(CLI), results=output
    )


def main(base, root):
    root.mkdir(parents=True, exist_ok=True)
    sessions = {
        s["id"]: s for s in data("sessions") if s["arm"] == "current" and s["resolved"] == "0"
    }
    misses = [
        r["id"]
        for r in data("commands")
        if r["id"] in sessions and r["arm"] == "current" and int(r["initial_memo"]) == 0
    ]
    assert len(set(misses)) == len(misses) == 8
    schedule = {c["id"]: c for c in plan()}
    combined = []
    for k in sorted(misses):
        s = sessions[k]
        seq = extract(s, base)
        for cond in SETS:
            path = root / (k + "-" + cond + ".json")
            if not path.exists():
                write(path, replay(schedule[k], s, cond, seq))
            rec = get(path)
            assert (rec["id"], rec["head"], rec["variant"], rec["order"], rec["cli"]) == (
                k,
                s["head"],
                cond,
                seq,
                sha(CLI),
            )
            combined.append(rec)
        print(k, len(combined), flush=True)
    lines(DEST / "first-hit.jsonl", combined)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--runs", type=Path, required=True)
    a.add_argument("--out", type=Path, required=True)
    opts = a.parse_args()
    main(opts.runs.resolve(), opts.out.resolve())
