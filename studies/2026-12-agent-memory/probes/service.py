"""Check delivery and correction through a disposable, loopback-only m3m server."""

import argparse
import hashlib
import json
import re
import secrets
import select
import shutil
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

FILE = "export.py"
OLD = "Crane drops records after row 250. Keep its batch limit until the receiver is upgraded."
NEW = "Crane now accepts 1000 rows. Remove the old 250 row limit on the next export change."


def isolated(root):
    root.mkdir()
    for name in ("home", "data"):
        (root / name).mkdir()
    return dict(
        PATH="/usr/bin:/bin:/opt/homebrew/bin",
        HOME=str(root / "home"),
        XDG_DATA_HOME=str(root / "data"),
        TMPDIR=str(root),
        M3M_STORE=str(root / "store"),
        M3M_UPDATE="off",
        GIT_ALLOW_PROTOCOL="file",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_AUTHOR_NAME="Probe",
        GIT_AUTHOR_EMAIL="probe@example.invalid",
        GIT_COMMITTER_NAME="Probe",
        GIT_COMMITTER_EMAIL="probe@example.invalid",
    )


def run(folder, env, *args, event=None):
    result = subprocess.run(
        args,
        cwd=folder,
        env=env,
        capture_output=True,
        text=True,
        timeout=30,
        input=None if event is None else json.dumps(event),
    )
    if result.returncode:
        raise RuntimeError(f"{args} failed: {result.stderr}")
    return result.stdout


class Client:
    def __init__(self, root, origin, binary, address, token, shared_identity=True):
        self.env = isolated(root)
        self.repo, self.binary = root / "repo", binary
        run(root, self.env, "git", "clone", "-q", str(origin), "repo")
        if shared_identity:
            # Local-path clones get different repository identities. Never contact this remote.
            run(
                self.repo,
                self.env,
                "git",
                "remote",
                "set-url",
                "origin",
                "https://example.invalid/lab/export.git",
            )
        run(self.repo, dict(self.env, M3M_SERVICE_TOKEN=token), binary, "init", "--service", address)

    def cli(self, *args):
        return run(self.repo, self.env, self.binary, *args)

    def hook(self, session, start=False):
        event = dict(cwd=str(self.repo), session_id=session)
        if start:
            self.env["M3M_SESSION"] = session
            event.update(hook_event_name="SessionStart", source="startup")
        else:
            event.update(
                hook_event_name="PostToolUse",
                tool_name="Bash",
                tool_input=dict(command=f"cat {FILE}"),
                tool_response=dict(stdout=(self.repo / FILE).read_text(), stderr="", interrupted=False),
            )
        return run(
            self.repo,
            dict(self.env, M3M_SESSION=session),
            self.binary,
            "hook",
            "session-start" if start else "read",
            "--harness",
            "codex",
            event=event,
        )


def examine(root, cli, server):
    origin = root / "origin"
    env = isolated(origin)
    run(origin, env, "git", "init", "-qb", "main")
    (origin / FILE).write_text("def batch_size():\n    return 250\n")
    run(origin, env, "git", "add", FILE)
    run(origin, env, "git", "commit", "-qm", "test: add export policy")
    folder = root / "service"
    server_env = isolated(folder)
    tokens = {name: secrets.token_hex(32) for name in ("writer", "reader", "waiting", "control", "local")}
    token_file = folder / "tokens"
    with token_file.open("x") as stream:
        for name, token in tokens.items():
            workspace = "other" if name == "control" else "experiment"
            print(hashlib.sha256(token.encode()).hexdigest(), name, workspace, file=stream)
    process = subprocess.Popen(
        [server, "--listen", "127.0.0.1:0", "--data", "data", "--tokens", "tokens"],
        cwd=folder,
        env=server_env,
        text=True,
        stdout=subprocess.PIPE,
    )
    try:
        if not select.select([process.stdout], [], [], 30)[0]:
            raise TimeoutError("No ready line from the local m3m server")
        line = process.stdout.readline().strip()
        ready = re.fullmatch(r"Listening on (http://127\.0\.0\.1:\d+)", line)
        if not ready:
            raise RuntimeError(f"Server did not announce a loopback address: {line!r}")
        clients = {n: Client(root / n, origin, cli, ready[1], t, n != "local") for n, t in tokens.items()}
        return exercise(**clients)
    finally:
        process.terminate()
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()
        process.stdout.close()


def exercise(writer, reader, waiting, control, local):
    seen = {}

    def observe(step, text):
        claims = [name for name, value in [("old", OLD), ("new", NEW)] if value in text]
        seen[step] = "+".join(claims) if claims else "neither"

    reader.hook("already-open", start=True)
    observe("before_write", reader.cli("lookup", FILE))
    writer.cli("link", FILE + ":2", "--reason", OLD)
    observe("existing_session_first_read", reader.hook("already-open"))
    reader.hook("first", start=True)
    observe("new_session_first_read", reader.hook("first"))
    observe("reader_lookup", reader.cli("lookup", FILE))
    observe("other_workspace_after_write", control.cli("lookup", FILE))
    observe("local_origin_after_write", local.cli("lookup", FILE))
    # This separate client starts with the old record but has not opened the file.
    waiting.hook("active", start=True)

    # The external receiver changes while the code and Git commit stay identical.
    match = re.search(r"\bm-[0-9a-f]{6,}\b", writer.cli("lookup", FILE))
    if not match:
        raise RuntimeError("The writer could not read back its own link")
    identifier = match[0]
    current = json.loads(writer.cli("show", identifier, "--json"))
    writer.cli("update", identifier, "--expect", current["token"], "--reason", NEW)
    observe("waiting_first_read_after_correction", waiting.hook("active"))
    observe("waiting_explicit_lookup", waiting.cli("lookup", FILE))
    observe("waiting_read_after_lookup", waiting.hook("active"))
    observe("same_session_repeated_read", reader.hook("first"))
    reader.hook("second", start=True)
    observe("new_session_after_correction", reader.hook("second"))
    observe("reader_lookup_after_correction", reader.cli("lookup", FILE))
    observe("other_workspace_after_correction", control.cli("lookup", FILE))
    observe("local_origin_after_correction", local.cli("lookup", FILE))
    for key, expected in [
        ("before_write", "neither"),
        ("new_session_first_read", "old"),
        ("reader_lookup", "old"),
        ("new_session_after_correction", "new"),
        ("reader_lookup_after_correction", "new"),
        ("waiting_explicit_lookup", "new"),
        ("other_workspace_after_write", "neither"),
        ("other_workspace_after_correction", "neither"),
        ("local_origin_after_write", "neither"),
        ("local_origin_after_correction", "neither"),
    ]:
        if seen[key] != expected:
            raise RuntimeError(f"Expected {expected} for {key}, got {seen[key]}")
    return seen


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--server", required=True, type=Path, help="path to m3m-server")
    opts = parser.parse_args()
    cli = shutil.which("m3m")
    if not cli:
        parser.error("Install m3m on PATH")
    with TemporaryDirectory(prefix="m3m-handoff-") as tmp:
        print(json.dumps(examine(Path(tmp).resolve(), cli, opts.server.resolve()), indent=2))
