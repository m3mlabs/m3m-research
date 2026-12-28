"""Replay synthetic post-tool events against an engine-enabled m3m. No model or service."""

import argparse
import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

FILE = "api/limits.py"
CODE = 'def error():\n    # Shown in the browser.\n    return {"message": "Too many requests."}\n'
REASON = "Old clients compare the exact message before retrying. Preserve it when adding a wait time."
FACT = "Client retry requires a byte-for-byte match of the message."


def probe(folder, m3m, rg):
    repo = folder / "repo"
    path = repo / FILE
    path.parent.mkdir(parents=True)
    path.write_text(CODE)
    (repo / "support.txt").write_text(FACT + "\n")
    env = {
        "PATH": os.pathsep.join([str(Path(rg).parent), "/usr/bin", "/bin", "/opt/homebrew/bin"]),
        "HOME": str(folder / "home"),
        "XDG_DATA_HOME": str(folder / "data"),
        "TMPDIR": str(folder),
        "M3M_STORE": str(folder / "store"),
        "M3M_UPDATE": "off",
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_AUTHOR_NAME": "Probe",
        "GIT_AUTHOR_EMAIL": "probe@example.invalid",
        "GIT_COMMITTER_NAME": "Probe",
        "GIT_COMMITTER_EMAIL": "probe@example.invalid",
    }
    for key in ("HOME", "XDG_DATA_HOME"):
        Path(env[key]).mkdir()

    def run(*args, event=None, session="setup", expected=0):
        result = subprocess.run(
            args,
            cwd=repo,
            env=dict(env, M3M_SESSION=session),
            capture_output=True,
            text=True,
            input=json.dumps(event) if event else None,
        )
        if result.returncode != expected:
            raise RuntimeError(f"{args}: unexpected status {result.returncode}, {result.stderr}")
        return result.stdout

    run("git", "init", "-qb", "main")
    run("git", "remote", "add", "origin", str(folder / "origin.git"))
    run("git", "add", FILE, "support.txt")
    run("git", "commit", "-qm", "test: add rate error")
    run(m3m, "link", FILE + ":3", "--reason", REASON)

    def post(harness, session, tool, args, response):
        event = dict(
            session_id=session,
            cwd=str(repo),
            hook_event_name="PostToolUse",
            tool_name=tool,
            tool_input=args,
            tool_response=response,
        )
        if harness == "codex":
            event["turn_id"] = "probe"
        raw = run(m3m, "hook", "read", "--harness", harness, event=event, session=session)
        if not raw.strip():
            return "silent"
        context = json.loads(raw)["hookSpecificOutput"]["additionalContext"]
        if REASON in context:
            return "reason"
        if "m3m lookup" in context:
            return "lookup hint"
        raise ValueError(f"Unclassified m3m output: {context!r}")

    def shell(harness, session, command, expected=0):
        # Only the fixed commands below run. Pass the actual stdout from this toy repository.
        out = run("/bin/sh", "-c", command, expected=expected, session=session)
        if REASON in out:
            raise AssertionError("Reason leaked into ordinary tool output")
        hook = post(
            harness, session, "Bash", {"command": command}, dict(stdout=out, stderr="", interrupted=False)
        )
        output = "source fact" if FACT in out else "code" if out else "empty"
        return expected, output, hook

    results = []
    for harness in ("claude-code", "codex"):

        def record(action, value):
            results.append((harness, action, *value))

        for command, code in [
            ("rg -n retry .", 0),
            ("rg -n retry support.txt api/limits.py", 0),
            ("rg -n retry api/limits.py || true", 0),
            ("rg -n retry api || true", 0),
            ("rg -n 'Too many requests' .", 0),
            ("rg -n message api", 0),
            ("rg -n message api/limits.py", 0),
            ("rg -n browser api/limits.py", 0),
            ("rg -n nonexistent api/limits.py", 1),
            ("rg -n nonexistent api/limits.py || true", 0),
            ("grep -n message api/limits.py", 0),
            ("git grep -n message", 0),
            ("cat api/limits.py", 0),
            ("sed -n '1p' api/limits.py", 0),
            ("sed -n '3p' api/limits.py", 0),
        ]:
            record(command, shell(harness, f"fresh-{len(results)}", command, code))
        if harness == "claude-code":
            read = post(
                harness,
                "read",
                "Read",
                {"file_path": str(path)},
                dict(
                    type="text",
                    file=dict(filePath=str(path), content=CODE, startLine=1, numLines=3, totalLines=3),
                ),
            )
            record("Read file", (0, "code", read))
            grep = post(
                harness,
                "grep",
                "Grep",
                dict(pattern="message", path=str(path), output_mode="content"),
                dict(
                    mode="content",
                    numFiles=1,
                    filenames=[str(path)],
                    content=CODE.splitlines()[2],
                    numLines=1,
                ),
            )
            record("Grep content with file path", (0, "code", grep))

        session = f"{harness}-sequence"
        for command in ("rg -n 'Too many requests' .", "cat api/limits.py", "cat api/limits.py"):
            record("sequence: " + command, shell(harness, session, command))

        for previous in (False, True):
            session = f"{harness}-lookup-{previous}"
            if previous:
                record(
                    "before lookup: rg -n nonexistent . || true",
                    shell(harness, session, "rg -n nonexistent . || true"),
                )
            text = run(m3m, "lookup", FILE + ":3", session=session)
            if REASON not in text:
                raise AssertionError("Explicit lookup missed the seeded reason")
            record("lookup after miss" if previous else "lookup without search", (0, "reason", "direct"))
    print(run(m3m, "--version").strip(), run(rg, "--version").splitlines()[0], file=sys.stderr)
    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--m3m", type=Path, default=Path("./m3m"), help="local engine-enabled CLI")
    m3m_cli, ripgrep = parser.parse_args().m3m.resolve(), shutil.which("rg")
    if not m3m_cli.is_file() or not ripgrep:
        sys.exit("Supply an engine-enabled --m3m path and install Git and ripgrep.")
    with TemporaryDirectory(prefix="m3m-recall-") as tmp:
        rows = probe(Path(tmp).resolve(), m3m_cli, ripgrep)
    writer = csv.writer(sys.stdout, lineterminator="\n")
    writer.writerow(["event_format", "action", "status", "tool_output", "memory_response"])
    writer.writerows(rows)
