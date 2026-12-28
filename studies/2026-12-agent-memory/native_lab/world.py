"""Disposable Git clones with no history, tokens or data from the user's projects."""

import contextlib
import hashlib
import json
import re
import secrets
import select
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path


def command(cwd, env, *args):
    res = subprocess.run(args, env=env, cwd=cwd, text=True, capture_output=True, timeout=45)
    if res.returncode:
        raise RuntimeError(f"{args[0:2]} ({res.returncode}): {res.stderr[:600]}")
    return res.stdout


def isolated(folder):
    for name in ("data", "home", "tmp"):
        (folder / name).mkdir(parents=True)
    return dict(
        HOME=str(folder / "home"),
        XDG_DATA_HOME=str(folder / "data"),
        TMPDIR=str(folder / "tmp"),
        M3M_STORE=str(folder / "store"),
        M3M_UPDATE="off",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_CONFIG_GLOBAL="/dev/null",
        GIT_ALLOW_PROTOCOL="file",
        GIT_AUTHOR_NAME="Engineer",
        GIT_AUTHOR_EMAIL="dev@example.invalid",
        GIT_COMMITTER_NAME="Engineer",
        GIT_COMMITTER_EMAIL="dev@example.invalid",
        PATH="/usr/bin:/bin:/opt/homebrew/bin",
    )


@contextlib.contextmanager
def service(folder, server):
    """Separate server, token file, local credentials and database on every assignment."""
    if not server:
        yield None, {}
        return
    env = isolated(folder)
    tokens = {name: secrets.token_hex(32) for name in ("editor", "observer")}
    with (folder / "tokens").open("x") as f:
        for name, secret in tokens.items():
            print(hashlib.sha256(secret.encode()).hexdigest(), name, "lab", file=f)
    with subprocess.Popen(
        [server, "--listen", "127.0.0.1:0", "--data", "data", "--tokens", "tokens"],
        cwd=folder,
        env=env,
        text=True,
        stdout=subprocess.PIPE,
    ) as p:
        try:
            if not select.select([p.stdout], [], [], 30)[0]:
                raise TimeoutError("Local server startup")
            match = re.fullmatch(r"Listening on (http://127\.0\.0\.1:\d+)", p.stdout.readline().strip())
            if not match:
                raise RuntimeError("No loopback server")
            yield match[1], tokens
        finally:
            p.terminate()
            try:
                p.wait(timeout=10)
            except subprocess.TimeoutExpired:
                p.kill()
                p.wait()


class World:
    def __init__(self, folder, cli, files, links, url=None, tokens=None):
        self.root = folder
        self.cli = str(cli)
        self.repo = folder / "repo"
        self.repo.mkdir()
        self.env = isolated(folder / "editor")
        self.env["GIT_AUTHOR_DATE"] = self.env["GIT_COMMITTER_DATE"] = "2026-07-11T10:00:00Z"
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", "https://example.invalid/work/ledger.git")
        for name, content in files.items():
            f = self.repo / name
            f.parent.mkdir(exist_ok=True, parents=True)
            f.write_text(content)
        self.git("add", ".")
        self.git("commit", "-qm", "feat: prepare for the July release")
        self.head = self.git("rev-parse", "HEAD").strip()
        self.observer = None
        self.observer = folder / "observer" / "repo"
        self.other = isolated(folder / "observer")
        command(folder, self.other, "git", "clone", "-q", str(self.repo), str(self.observer))
        command(
            self.observer,
            self.other,
            "git",
            "remote",
            "set-url",
            "origin",
            "https://example.invalid/work/ledger.git",
        )
        if url:
            for actor, repo, env in [
                ("editor", self.repo, self.env),
                ("observer", self.observer, self.other),
            ]:
                command(
                    repo, dict(env, M3M_SERVICE_TOKEN=tokens[actor]), self.cli, "init", "--service", url
                )
        else:
            self.other["M3M_STORE"] = self.env["M3M_STORE"]
        for spans, reason in links:
            self.m3m("link", *spans, "--reason", reason)
        # Preserve mainline history, then give the implementation and the next read
        # the same feature branch. A replacement can refer to an uncommitted edit.
        for repo, env in [(self.repo, self.env), (self.observer, self.other)]:
            command(repo, env, "git", "checkout", "-qb", "ops/july")
            with (repo / ".git/info/exclude").open("a") as f:
                print("\n.agents/\n.claude/\n__pycache__/", file=f)
        self.bin = folder / "bin"
        self.bin.mkdir()
        for name in ("python", "python3"):
            (self.bin / name).symlink_to(Path(sys.executable).resolve())
        # Agent shell uses the same private replica as the native hooks.
        shim = self.bin / "m3m"
        exports = [f"export {k}={shlex.quote(v)}" for k, v in self.env.items() if k != "PATH"]
        shim.write_text(
            "#!/bin/sh\n" + "\n".join(exports) + "\nexec " + shlex.quote(self.cli) + ' "$@"\n'
        )
        shim.chmod(0o700)

    def git(self, *args):
        return command(self.repo, self.env, "git", *args)

    def m3m(self, *args, observer=False):
        if observer and self.observer:
            return command(self.observer, self.other, self.cli, *args)
        return command(self.repo, self.env, self.cli, *args)

    def facts(self, observer=False):
        return json.loads(self.m3m("status", "--json", observer=observer))

    def tap(self, harness):
        info = self.root / "hook.json"
        info.write_text(
            json.dumps(
                dict(
                    cli=self.cli,
                    repo=str(self.repo),
                    env=self.env,
                    harness=harness,
                    events=str(self.root / "events.jsonl"),
                )
            )
        )
        return info


@contextlib.contextmanager
def trial(cli, server, files, links):
    with tempfile.TemporaryDirectory(prefix="m3m-case-") as tmp:
        root = Path(tmp).resolve()
        with service(root / "local", server) as (url, credentials):
            yield World(root, cli, files, links, url, credentials)
