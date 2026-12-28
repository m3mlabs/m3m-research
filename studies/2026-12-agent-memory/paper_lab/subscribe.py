"""Restricted native public-project and text-only calls using the operator subscription."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

from native_lab.clients import MODELS, launch, observe
from native_lab.tap import scrub

from .workspace import PLUGIN


def files_only(w, model):
    if model not in ("opus", "sonnet", "haiku"):
        raise ValueError("Unsupported client")
    args, env = launch(w, model, PLUGIN)
    config = json.loads(args[args.index("--settings") + 1])
    hook = shlex.join(
        [sys.executable, "-BS", str(Path(__file__).resolve().with_name("gate.py")), str(w.repo)]
    )
    config["hooks"]["PreToolUse"] = [{"hooks": [{"type": "command", "command": hook}]}]
    # Deny by default. No Bash call can pass the hook except simple read queries.
    config["sandbox"]["autoAllowBashIfSandboxed"] = False
    config["permissions"]["allow"] = ["Read", "Glob", "Grep", "Edit", "Write", "Skill"] + [
        f"Bash({cmd} *)"
        for cmd in (
            "git diff",
            "git log",
            "git show",
            "git status",
            "m3m status",
            "m3m lookup",
            "m3m show",
        )
    ]
    args[args.index("--settings") + 1] = json.dumps(config)
    return args, env


def text_only(model, prompt):
    if model not in ("opus", "sonnet", "haiku"):
        raise ValueError("Unsupported client")
    env = {
        k: os.environ[k]
        for k in ("HOME", "USER", "LOGNAME", "LANG", "SHELL", "TMPDIR")
        if k in os.environ
    }
    env.update(
        PATH="/usr/bin:/bin:/opt/homebrew/bin",
        TERM="dumb",
        NO_COLOR="1",
        CLAUDE_CODE_DISABLE_AUTO_MEMORY="1",
        DISABLE_AUTOUPDATER="1",
        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1",
    )
    args = [
        shutil.which("claude"),
        "-p",
        "--model",
        MODELS[model],
        "--effort",
        "medium",
        "--verbose",
        "--output-format",
        "stream-json",
        "--no-session-persistence",
        "--no-chrome",
        "--restricted",
        "--strict-mcp-config",
        "--setting-sources",
        "",
        "--permission-mode",
        "dontAsk",
        "--tools",
        "",
        "--system-prompt",
        prompt,
    ]
    return args, env


def dispatch(configuration, root, repo, text, save_to):
    args, env = configuration
    started = time.time()
    visible = []
    with (root / "stderr").open("w") as err, save_to.open("x") as log:
        with subprocess.Popen(
            args, cwd=repo, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=err, text=True
        ) as p:
            p.stdin.write(text + "\n")
            p.stdin.close()
            for line in p.stdout:
                if not line.startswith("{"):
                    continue
                row = observe(json.loads(line))
                if not row:
                    continue
                row["t"] = time.time()
                safe = scrub(
                    json.dumps(row, ensure_ascii=False)
                    .replace(str(repo), ".")
                    .replace(str(root), "<trial>")
                )
                print(safe, file=log, flush=True)
                visible.append(json.loads(safe))
    channel = root / "events.jsonl"
    hooks = [json.loads(s) for s in channel.read_text().splitlines()] if channel.exists() else []
    diag = scrub((root / "stderr").read_text()[-500:]) if p.returncode else ""
    return dict(
        rc=p.returncode,
        seconds=round(time.time() - started, 3),
        hooks=hooks,
        diagnostics=diag,
        trace=visible,
    )
