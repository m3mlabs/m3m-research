"""Controlled replay of the order of file reads. Never execute the observed command."""

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

from .collect import sha, write
from .design import plan
from .effects import DEST, data
from .history import SCHEMA, archive, background, reasons
from .observe import find_record, normalized
from .score import get, lines
from .workspace import CLI, lookup, setup

DOCS = "docs/*.txt"
EXTRA = ["README.txt", "accounts.csv", "docs/admin.txt", "docs/preview.txt", "docs/replay.txt"]


def scenarios():
    yield "alone", [SCHEMA]
    for j in range(len(EXTRA) + 1):
        yield f"after{j}", EXTRA[:j] + [SCHEMA] + EXTRA[j:]
    yield "late", EXTRA[:2] + [DOCS, SCHEMA]
    yield "early", [SCHEMA] + EXTRA[:2] + [DOCS]
    yield "control", [DOCS]


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def send(w, adapter, session, command=None):
    start = command is None
    event = "SessionStart" if start else "PostToolUse"
    payload = dict(cwd=str(w.repo), session_id=session, hook_event_name=event)
    if start:
        payload["source"] = "startup"
    else:
        files = [p for item in command for p in sorted(w.repo.glob(item))]
        assert all(f.is_file() and f.resolve().is_relative_to(w.repo) for f in files)
        output = "".join(p.read_text() for p in files)
        payload.update(
            tool_name="Bash",
            tool_input={"command": "cat " + " ".join(command)},
            tool_response={"stdout": output, "stderr": "", "interrupted": False},
        )
    proc = subprocess.run(
        [CLI, "hook", "session-start" if start else "read", "--harness", adapter],
        cwd=w.repo,
        env=w.env,
        text=True,
        input=json.dumps(payload),
        capture_output=True,
        timeout=30,
        check=True,
    )
    if start or not proc.stdout.strip():
        return proc.stdout
    return json.loads(proc.stdout).get("hookSpecificOutput", {}).get("additionalContext", "")


def result(c, version, message):
    body = normalized(message)
    matches = [j for j in range(6) if version in find_record(c, j, "memo", body)]
    bg = [j for j, (_, text) in enumerate(background(c)) if text in body]
    return dict(
        matches=matches,
        unrelated=bg,
        size=len(message),
        digest=digest(message),
        capacity="no room in this call" in body,
        named=SCHEMA in body.partition("no room in this call")[2],
        limit="omitted" in body,
    )


def replay(c, arm, head):
    v = int(arm == "current")
    with setup(c, arm, archive(c)) as w:
        assert w.head == head
        entries = sorted(r["reason"] for r in lookup(w))
        assert entries == sorted(reasons(c, v))
        results = []
        for adapter in ("claude-code", "codex"):
            for name, cmd in scenarios():
                key = "-".join((c["id"], arm, adapter, name))
                opening = send(w, adapter, key)
                assert not result(c, v, opening)["matches"]
                first = send(w, adapter, key, cmd)
                second = send(w, adapter, key, [SCHEMA])
                results.append(
                    dict(
                        adapter=adapter,
                        condition=name,
                        initial=result(c, v, first),
                        isolated=result(c, v, second),
                    )
                )
        return dict(
            id=c["id"],
            arm=arm,
            head=head,
            lookup=[digest(text) for text in entries],
            results=results,
            cli=sha(CLI),
        )


def main(base, test):
    heads = {(r["id"], r["arm"]): r["head"] for r in data("sessions")}
    base.mkdir(exist_ok=True, parents=True)
    all_rows = []
    for c in plan():
        if not c["lapse"]:
            continue
        for arm in c["arms"]:
            if arm == "archive":
                continue
            key, head = c["id"], heads[c["id"], arm]
            path = base / (key + "-" + arm + ".json")
            if not path.exists():
                write(path, replay(c, arm, head))
            row = get(path)
            assert (row["id"], row["arm"], row["head"], row["cli"]) == (key, arm, head, sha(CLI))
            all_rows.append(row)
            if test:
                for r in row["results"]:
                    print(
                        r["adapter"],
                        r["condition"],
                        *[
                            (len(q["matches"]), len(q["unrelated"]), q["capacity"], q["named"])
                            for q in (r["initial"], r["isolated"])
                        ],
                    )
                return
            if len(all_rows) % 12 == 0:
                print(len(all_rows), flush=True)
    assert len(all_rows) == 96
    lines(DEST / "batching.jsonl", all_rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--probe", action="store_true")
    args = p.parse_args()
    main(args.out.resolve(), args.probe)
