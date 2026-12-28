"""Invoke stock clients once per assignment. Clients own the model, tools and stopping."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .tap import scrub

MODELS = {
    "sol": "gpt-6-sol",
    "sonnet": "claude-sonnet-5-5",
    "luna": "gpt-6-luna",
    "astra": "gpt-6-astra",
    "haiku": "claude-haiku-5-5",
    "opus": "claude-opus-5-5",
}


def setting(value):
    if isinstance(value, dict):
        return "{" + ",".join(k + "=" + setting(v) for k, v in value.items()) + "}"
    if isinstance(value, list):
        return "[" + ",".join(map(setting, value)) + "]"
    return json.dumps(value)


def launch(world, model, plugin):
    codex = MODELS[model].startswith("gpt-")
    harness = "codex" if codex else "claude-code"
    binary = shutil.which("codex" if codex else "claude")
    # Credentials stay with the installed native clients. No provider API keys or paths
    # to the developer's services are inherited by the experiment.
    env = {
        k: os.environ[k]
        for k in ("HOME", "USER", "LOGNAME", "LANG", "SHELL", "TMPDIR")
        if k in os.environ
    }
    shell = dict(
        PATH=os.pathsep.join(
            [
                str(world.bin),
                str(Path(shutil.which("rg")).parent),
                "/usr/bin",
                "/bin",
                "/opt/homebrew/bin",
            ]
        ),
        **{k: v for k, v in world.env.items() if k not in ("HOME", "PATH", "TMPDIR")},
    )
    env.update(shell)
    env.update(
        TERM="dumb",
        NO_COLOR="1",
        CLAUDE_CODE_DISABLE_AUTO_MEMORY="1",
        DISABLE_AUTOUPDATER="1",
        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
    )
    adapter = world.repo / ".agents" if codex else world.root / "m3m-plugin"
    skills = adapter / "skills" / "m3m"
    shutil.copytree(plugin / "skills" / "m3m", skills)
    tap = shlex.join(
        [
            sys.executable,
            "-BS",
            str(Path(__file__).resolve().with_name("tap.py")),
            str(world.tap(harness)),
        ]
    )
    events = ["SessionStart", "PostToolUse"]
    if codex:
        events += ["PreModelRequest", "PostModelRequest"]
    else:
        events += ["PostToolUseFailure"]
    hooks = {key: [{"hooks": [{"type": "command", "command": tap}]}] for key in events}
    hooks["SessionStart"][0]["hooks"].insert(
        0, {"type": "command", "command": shlex.join(["/bin/cat", str(plugin / "context.md")])}
    )
    if codex:
        # Use only the two audited commands above. Do not persist any user or project trust.
        for root in (
            Path.home() / ".codex",
            Path("/etc/codex"),
            world.repo / ".codex",
            *world.repo.parents,
        ):
            if (root / "hooks.json").exists() or (root / ".codex" / "hooks.json").exists():
                raise RuntimeError("Unexpected hooks outside the experiment")
        args = [
            binary,
            "exec",
            "--json",
            "--ephemeral",
            "--no-subagents",
            "--ignore-user-config",
            "--sandbox",
            "workspace-write",
            "--add-dir",
            str(world.root / "editor"),
            "--disable",
            "plugins",
            "--disable",
            "apps",
            "--disable",
            "memories",
            "--disable",
            "shell_snapshot",
            "--dangerously-bypass-hook-trust",
            "--model",
            MODELS[model],
        ]
        conf = {
            "hooks": hooks,
            "model_reasoning_effort": "medium",
            "web_search": "disabled",
            "allow_login_shell": False,
            "shell_environment_policy.inherit": "none",
            "shell_environment_policy.set": dict(
                shell, HOME=world.env["HOME"], TMPDIR=world.env["TMPDIR"]
            ),
        }
        for key, value in conf.items():
            args += ["-c", key + "=" + setting(value)]
        return args + ["-"], env

    # Pass the released plugin manifest and skill explicitly in restricted mode.
    # The commands above already deliver the hooks, so do not install a second copy.
    shutil.copytree(plugin / ".claude-plugin", adapter / ".claude-plugin")
    commands = [
        "m3m lookup",
        "m3m show",
        "m3m link",
        "m3m update",
        "m3m retire",
        "m3m status",
        "m3m drift",
        "m3m --help",
        "m3m confirm",
        "git diff",
        "git status",
        "git log",
        "git show",
        "cat",
        "head",
        "tail",
        "ls",
        "rg",
        "grep",
        "find",
        "wc",
        "pwd",
        "sed -n",
        "nl",
        "cd",
        "echo",
        "python -m unittest",
        "python -B -m unittest",
        "python3 -B -m unittest",
        "python3 -m unittest",
    ]
    config = dict(
        hooks=hooks,
        env=shell,
        autoMemoryEnabled=False,
        permissions=dict(
            allow=["Read", "Glob", "Grep", "Edit", "Write", "Skill"]
            + ["Bash(" + c + " *)" for c in commands]
        ),
        sandbox=dict(
            enabled=True,
            failIfUnavailable=True,
            autoAllowBashIfSandboxed=True,
            allowUnsandboxedCommands=False,
            filesystem=dict(allowWrite=[str(world.root / "editor")]),
            network=dict(allowedDomains=[]),
        ),
    )
    args = [
        binary,
        "-p",
        "--model",
        MODELS[model],
        "--effort",
        "medium",
        "--verbose",
        "--output-format",
        "stream-json",
        "--include-hook-events",
        "--no-session-persistence",
        "--no-chrome",
        "--restricted",
        "--strict-mcp-config",
        "--setting-sources",
        "",
        "--permission-mode",
        "dontAsk",
        "--plugin-dir",
        str(adapter),
        "--settings",
        json.dumps(config),
        "--tools",
        "Read,Glob,Grep,Edit,Write,Bash,Skill",
    ]
    return args, env


def observe(obj):
    """Whitelist observable actions and aggregate usage, never store model reasoning."""
    kind = obj.get("type")
    if kind == "system" and obj.get("subtype") == "init":
        return dict(
            kind="init",
            **{
                k: obj.get(k)
                for k in ("model", "tools", "skills", "permissionMode", "claude_code_version")
            },
        )
    if kind == "assistant":
        m = obj.get("message", {})
        return dict(
            kind="response",
            model=m.get("model"),
            usage=m.get("usage"),
            visible=[
                {k: b[k] for k in ("type", "text", "name", "id", "input") if k in b}
                for b in m.get("content", [])
                if b["type"] in ("tool_use", "text")
            ],
        )
    if kind == "user":
        parts = obj.get("message", {}).get("content", [])
        if isinstance(parts, list):
            results = [
                dict(
                    id=b.get("tool_use_id"),
                    error=b.get("is_error", False),
                    preview=str(b.get("content", ""))[:240],
                )
                for b in parts
                if isinstance(b, dict) and b.get("type") == "tool_result"
            ]
            if results:
                return dict(kind="tool_results", results=results)
    if kind == "result":
        return dict(
            kind="result",
            **{
                k: obj.get(k)
                for k in (
                    "result",
                    "errors",
                    "usage",
                    "modelUsage",
                    "subtype",
                    "permission_denials",
                    "total_cost_usd",
                    "is_error",
                    "num_turns",
                )
            },
        )
    if kind == "item.completed":
        item = obj["item"]
        if item["type"] in ("agent_message", "command_execution", "file_change", "error"):
            return dict(
                kind=item["type"],
                **{k: item.get(k) for k in ("text", "command", "exit_code", "changes", "message")},
                output=item.get("aggregated_output", "")[:5000],
            )
    if kind in ("turn.completed", "turn.failed", "error", "rate_limit_event"):
        return dict(
            kind=kind, **{k: obj[k] for k in ("usage", "message", "error", "rate_limit_info") if k in obj}
        )
    return None


def run(world, model, plugin, prompt, log):
    args, env = launch(world, model, plugin)
    start = time.time()
    public = []
    with (world.root / "stderr").open("w") as stderr, log.open("x") as trace:
        with subprocess.Popen(
            args,
            env=env,
            cwd=world.repo,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=stderr,
            text=True,
        ) as p:
            p.stdin.write(prompt + "\n")
            p.stdin.close()
            for line in p.stdout:
                if not line.startswith("{"):
                    continue
                row = observe(json.loads(line))
                if row:
                    row["t"] = time.time()
                    safe = (
                        json.dumps(row, ensure_ascii=False)
                        .replace(str(world.repo), ".")
                        .replace(str(world.root), "<trial>")
                    )
                    safe = scrub(safe)
                    print(safe, file=trace, flush=True)
                    public.append(json.loads(safe))
    errors = (world.root / "stderr").read_text()
    events = world.root / "events.jsonl"
    hooks = [json.loads(s) for s in events.read_text().splitlines()] if events.exists() else []
    return dict(
        rc=p.returncode,
        seconds=round(time.time() - start, 3),
        hooks=hooks,
        diagnostics=scrub(errors[-1500:]) if p.returncode or not hooks else "",
        trace=public,
    )
