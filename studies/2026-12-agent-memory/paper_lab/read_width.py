"""Replay K handoffs with a fixed set of full-file and bounded reads."""

import argparse
import json
import subprocess
from pathlib import Path

from .collect import sha, write
from .display import match
from .effects import DEST, lines_of
from .handoff import adopt, previous
from .history import SCHEMA, TARGET, archive, digest
from .ownership import FRAME
from .score import get, lines
from .workspace import CLI, setup

FILES = {"schema": (SCHEMA, 6), "exporter": (TARGET, 3)}


def message(w, client, session, command=None, value=None):
    stage = "read" if command else "session-start"
    data = dict(cwd=str(w.repo), session_id=session)
    if command:
        data.update(
            hook_event_name="PostToolUse",
            tool_name="Bash",
            tool_input={"command": command},
            tool_response={"stdout": value, "stderr": "", "interrupted": False},
        )
    else:
        data.update(hook_event_name="SessionStart", source="startup")
    p = subprocess.run(
        [CLI, "hook", stage, "--harness", client],
        cwd=w.repo,
        env=w.env,
        input=json.dumps(data),
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    if command and p.stdout.strip():
        return json.loads(p.stdout).get("hookSpecificOutput", {}).get("additionalContext", "")
    return p.stdout


def measure(body, claims, size):
    keys, extras = match(body, claims)
    assert not extras
    return dict(
        keys=keys,
        suggested="m3m lookup " in body,
        count_only="not shown." in body and not keys,
        chars=len(body),
        source=size,
        digest=digest(body),
    )


def exercise(w, client, base, label, claims, before):
    path, n = FILES[label]
    src = (w.repo / path).read_text()
    rows = src.splitlines(keepends=True)
    assert len(rows) >= n + 3
    result = {}
    for amount in [0, 1, 2, 3, 6] if n == 6 else [0, 1, 3]:
        session = f"{base}-{client}-{label}-{amount}"
        intro = message(w, client, session)
        assert not match(intro, claims)[0]
        body = message(w, client, session, "cat " + path, src)
        initial = measure(body, claims, len(src))
        if client == "codex":
            assert initial["digest"] == before["hook_hash"]
            assert initial["keys"] == before["hook"]
        if amount == 0:
            result["initial"] = initial
            follow = message(w, client, session, "cat " + path, src)
            result["again"] = [measure(follow, claims, len(src))]
            continue
        assert result["initial"] == initial
        values = []
        for j in range(4, 4 + n, amount):
            spec = str(j) if amount == 1 else f"{j},{j + amount - 1}"
            output = "".join(rows[j - 1 : j - 1 + amount])
            command = f"sed -n '{spec}p' {path}"
            text = message(w, client, session, command, output)
            values.append(measure(text, claims, len(output)))
        result[str(amount)] = values
    return result


def run_one(parent, original, claims):
    k, a = original["id"], original["arm"]
    source = previous(parent / "ownership" / k / a)
    c = FRAME[k]
    with setup(c, "archive", archive(c)) as w:
        adopt(w, source / "carry")
        comparison = {}
        for label, (name, _) in FILES.items():
            current = original["probes"][label]
            plain = measure(w.m3m("lookup", name), claims, 0)
            routes = {}
            for client in ("claude-code", "codex"):
                routes[client] = exercise(w, client, k + a, label, claims, current)
            comparison[label] = dict(lookup=plain, **routes)
        return dict(id=k, arm=a, files=comparison)


def main(parent, probe):
    folder = parent / "width"
    folder.mkdir(exist_ok=True)
    cli = sha(CLI)
    rows = []
    notes = {
        (r["id"], r["arm"]): {
            c["key"]: c["reason"] for c in r["claims"] if c["action"] != "removed"
        }
        for r in lines_of("ownership-claims")
    }
    for i, rec in enumerate(lines_of("ownership-probes"), 1):
        k, arm = rec["id"], rec["arm"]
        claims = notes[k, arm]
        path = folder / f"{k}-{arm}.json"
        inputs = digest([rec, claims, cli, sha(Path(__file__))])
        if not path.is_file() or probe:
            row = run_one(parent, rec, claims)
            row.update(cli=cli, inputs=inputs)
            if probe:
                for label, group in row["files"].items():
                    print(label, len(group["lookup"]["keys"]), group["lookup"]["chars"])
                    for adapter in ("codex", "claude-code"):
                        print(
                            adapter,
                            {
                                key: [(len(r["keys"]), r["chars"]) for r in seq]
                                for key, seq in group[adapter].items()
                                if key != "initial"
                            },
                        )
                return
            write(path, row)
        row = get(path)
        assert (row["id"], row["arm"], row["inputs"]) == (k, arm, inputs)
        rows.append(row)
        if i % 8 == 0:
            print(i, "stores")
    assert len(rows) == 192
    lines(DEST / "read-width.jsonl", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--probe", action="store_true")
    args = p.parse_args()
    main(args.root.resolve(), args.probe)
