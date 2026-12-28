"""Script the same human handoff at different locations and inspect a fresh reader's first hook."""

import argparse
import csv
import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from field_lab.history import git
from native_lab.world import command, isolated, service

from .julia import PROJECT
from .session import checkout
from .sources import HERE, RAW, repositories

EARLY = (
    "Changing where a syntax error is reported can alter the tag for an unfinished call. "
    "The new examples use Meta.parse. Verify whole-input parsing separately before assuming it behaves the same way."
)
LATER = (
    "For incomplete input with trailing comments, check both single statements and the full input. "
    "The hook depends on the last significant byte in the stream. Recheck both modes when token handling changes."
)
INITIAL = ["src/hooks.jl:183", "test/hooks.jl:184", "test/hooks.jl:200"]
REVISED = ["src/hooks.jl:183-185", "test/hooks.jl:183", "test/hooks.jl:506-508"]
HELPER = "src/parse_stream.jl:1261"
SOURCE = "src/core/parse_stream.jl"
TEST = "test/hooks.jl"
VERSION = "m3m 0.1.2"


def targets(raw, root):
    repo = next(path for name, path, _ in repositories(raw) if name == PROJECT)
    with (HERE.parent / "results/replay-julia-window.csv").open() as f:
        jobs = {int(r["pr"].split("/")[-1]): r for r in csv.DictReader(f)}
    clones = []
    for i, rev in enumerate(
        [jobs[518]["landing"], jobs[538]["checkout"], jobs[538]["landing"], jobs[566]["checkout"]]
    ):
        clone = root / str(i)
        checkout(repo, clone, rev)
        git(clone, "remote", "add", "origin", "https://example.invalid/public/JuliaSyntax.jl.git")
        clones.append(clone)
    for i, path, line, part in (
        (0, "src/hooks.jl", 183, "_incomplete_tag(tree, pos_before_trivia)"),
        (0, TEST, 184, '"f(1, "'),
        (0, TEST, 200, "incomplete_tag(Meta.parse"),
        (1, "src/hooks.jl", 183, "_incomplete_tag(tree, pos_before_trivia)"),
        (2, "src/hooks.jl", 183, "last_non_whitespace_byte"),
        (2, TEST, 183, '"f(1, "'),
        (2, TEST, 508, "incomplete_tag(ex.args[end])"),
        (2, "src/parse_stream.jl", 1261, "function last_non_whitespace_byte"),
        (3, SOURCE, 968, "function last_non_whitespace_byte"),
        (3, TEST, 508, "incomplete_tag(ex.args[end])"),
    ):
        if part not in (clones[i] / path).read_text().splitlines()[line - 1]:
            raise ValueError("Check the dated selection")
    return clones


def api(repo, env, cli, *args):
    reply = json.loads(command(repo, env, cli, *args, "--json"))
    if reply.get("pending"):
        raise ValueError("Pending service write")
    return reply


def hook(repo, env, cli, event, **fields):
    data = dict(cwd=str(repo), session_id="reader", hook_event_name=event, **fields)
    verb = "read" if event == "PostToolUse" else "session-start"
    r = subprocess.run(
        [cli, "hook", verb, "--harness", "codex"],
        cwd=repo,
        env=env,
        input=json.dumps(data),
        text=True,
        capture_output=True,
        check=True,
        timeout=30,
    )
    if event == "SessionStart":
        return r.stdout
    if not r.stdout.strip():
        return ""
    return json.loads(r.stdout).get("hookSpecificOutput", {}).get("additionalContext", "")


def which(text):
    return (
        "+".join(k for k, reason in [("original", EARLY), ("revised", LATER)] if reason in text) or "none"
    )


def inspect(repo, env, cli, path, line, tool):
    first = which(hook(repo, env, cli, "SessionStart", source="startup"))
    if tool in ("search", "source_tree"):
        args = ["rg", "-n", "last_non_whitespace_byte", "src" if tool == "source_tree" else path]
    elif tool == "excerpt":
        args = ["sed", "-n", "963,982p", path]
    else:
        args = ["cat", path]
    executable = shutil.which("rg") if args[0] == "rg" else args[0]
    if not executable:
        raise ValueError("Install ripgrep to replay the shell search")
    response = command(repo, env, executable, *args[1:])
    if tool == "source_tree" and f"{path}:{line}:" not in response:
        raise ValueError("Search missed the selected site")
    if not response.strip():
        raise ValueError("Missing tool result")
    context = hook(
        repo,
        env,
        cli,
        "PostToolUse",
        tool_name="Bash",
        tool_input={"command": " ".join(args)},
        tool_response={"stdout": response, "stderr": "", "interrupted": False},
    )
    # A manual lookup can refresh a replica. It must come after the initial event.
    lookup = api(repo, env, cli, "lookup", f"{path}:{line}")
    labels = sorted({s["at"]["resolution"] for s in lookup["sites"]})
    return dict(
        start=first, hook=which(context), lookup=which(json.dumps(lookup["sites"])), resolution=labels
    )


def probe(clones, root, cli, server, arm):
    with service(root / "server", server) as (url, tokens):

        def replica(i, name, role):
            repo = clones[i]
            env = isolated(root / name)
            command(repo, dict(env, M3M_SERVICE_TOKEN=tokens[role]), cli, "init", "--service", url)
            return repo, env, cli

        if arm != "empty":
            writer = replica(0, "writer", "editor")
            saved = api(*writer, "link", *INITIAL, "--reason", EARLY)
        if arm in ("revised", "with_helper"):
            maintainer = replica(2, "maintainer", "observer")
            prior = api(*maintainer, "lookup", TEST + ":183")
            (mem,) = prior["sites"][0]["raises"]
            if mem["id"] != saved["id"] or mem["reason"] != EARLY:
                raise ValueError("Different handoff")
            selections = REVISED + ([HELPER] if arm == "with_helper" else [])
            replacement = api(
                *maintainer,
                "link",
                *selections,
                "--reason",
                LATER,
                "--replaces",
                mem["id"],
                "--expect",
                mem["token"],
            )
            if replacement["replaces"] not in (saved["id"], [saved["id"]]):
                raise ValueError("Replacement failed")

        if arm == "before_538":
            return {"caller": inspect(*replica(1, "earlier", "observer"), "src/hooks.jl", 183, "read")}
        options = [
            ("source_tree", SOURCE, 968, "source_tree"),
            ("search", SOURCE, 968, "search"),
            ("excerpt", SOURCE, 968, "excerpt"),
            ("read", SOURCE, 968, "read"),
            ("case", TEST, 183, "read"),
            ("assertion", TEST, 508, "read"),
            ("caller", "src/integration/hooks.jl", 211, "read"),
        ]
        return {
            key: inspect(*replica(3, key, "editor"), path, line, kind)
            for key, path, line, kind in options
        }


def run(raw, cli, server):
    with tempfile.TemporaryDirectory(prefix="parser-handoff-") as d:
        root = Path(d).resolve()
        version = command(root, isolated(root / "version"), cli, "--version").strip()
        if version != VERSION:
            raise ValueError("Use the recorded CLI version for comparison")
        clones = targets(raw, root)

        def once(tag):
            return {
                arm: probe(clones, root / tag / arm, cli, server, arm)
                for arm in ("empty", "before_538", "untouched", "revised", "with_helper")
            }

        first = once("first")
        if first != once("repeat"):
            raise ValueError("Inconsistent delivery")
        return dict(version=version, runs=2, scripted=True, results=first)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument(
        "--server", type=Path, default=HERE.parent / ".cache/native-0.1.2/target/debug/m3m-server"
    )
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    result = run(args.raw, args.cli.resolve(), args.server.resolve())
    with args.out.open("x") as f:
        print(json.dumps(result, indent=2), file=f)
    print(json.dumps(result))
