"""Exercise two study-build read adapters on real shell responses from the Helm versions."""

import hashlib
import json
import re
import shlex
import shutil
import subprocess
import tempfile
from pathlib import Path

from review.citation_frame import PAPER
from review.move_sample import BINARY
from review.verify import records

from .collect import sha
from .display import match
from .lint_build import REPO
from .lint_confirm import acknowledge, register, visit
from .lint_routes import CLI, REASON, save
from .projected_review import Workspace
from .score import lines

PLUGIN = CLI.parents[2] / "plugins/m3m"
NEEDLE = "warning alone breaks"
RG = shutil.which("rg")
INDICES = (14, 15, 19, 22)


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def examine(tool, repo, client, session, args=None):
    call, uid, _ = tool
    payload = dict(cwd=str(repo), session_id=session)
    verb = "session-start"
    if args:
        cmd, result = args
        verb = "read"
        payload.update(
            hook_event_name="PostToolUse",
            tool_name="Bash",
            tool_input=dict(command=cmd),
            tool_response=dict(stdout=result, stderr="", interrupted=False),
        )
    else:
        payload.update(hook_event_name="SessionStart", source="startup")
    env = dict(call.args[2], M3M_PLUGIN_ROOT=str(PLUGIN))
    out = subprocess.run(
        [CLI, "hook", verb, "--harness", client],
        cwd=repo,
        env=env,
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        check=True,
        timeout=60,
    )
    raw = out.stdout
    if raw.strip() and args:
        raw = json.loads(raw).get("hookSpecificOutput", {}).get("additionalContext", "")
    text = raw.replace(uid, "MEM").replace(str(repo), "CHECKOUT")
    bare, extra = match(text, {"reason": REASON})
    return dict(
        reason=bool(bare or extra),
        part=NEEDLE in text,
        suggestion="m3m lookup " in text,
        id="MEM" in text,
        chars=len(text),
        tag=digest(text.encode()),
    )


def commands(k, q):
    if k in ("validation", "call"):
        path, word, probes = q["file"], "validateTemplatesDir", ["validation", "control"]
    elif k == "assertion":
        path, word, probes = q["action"], "result.Errors", ["strict"]
    else:
        path, word, probes = q["error"], "templates/", ["fixture"]
    yield "file", "cat " + path, path
    yield "top", "sed -n '1p' " + path, path + ":1"
    for key in probes:
        file, spec = q[key].split(":")
        assert file == path and re.fullmatch(r"\d+(-\d+)?", spec)
        yield key, "sed -n '" + spec.replace("-", ",") + "p' " + file, q[key]
    yield "explicit", f"rg -n {word} {path}", None
    yield "project", f"rg -n {word}", None
    yield "history", f"git grep -n {word} HEAD", None


def execute(view, cmd):
    argv = shlex.split(cmd)
    search = argv[0] in ("rg", "git")
    if argv[0] == "rg":
        argv[0] = RG
    res = subprocess.run(
        argv,
        cwd=view.repo,
        env=view.home,
        stdin=subprocess.DEVNULL,
        capture_output=True,
        timeout=90,
    )
    assert res.returncode == 0 or (search and res.returncode == 1 and not res.stdout)
    assert not res.stderr
    output = res.stdout.decode()
    stamp = dict(
        command=cmd,
        bytes=len(res.stdout),
        lines=len(output.splitlines()),
        code=res.returncode,
        signature=digest(res.stdout),
    )
    return stamp, output


def fold(view, states, i, entry):
    seen = {}
    for k, state in states.items():
        call, uid, _ = state
        for kind, cmd, q in commands(k, entry["targets"]):
            if cmd not in seen:
                seen[cmd] = execute(view, cmd)
            brief, output = seen[cmd]
            item = dict(visit=i, site=k, read=kind, target=q, **brief)
            if q:
                rows = call("lookup", q, "--max-rows", "all")["sites"]
                matches = [r for x in rows for r in x["raises"]]
                assert not matches or [(r["id"], r["reason"]) for r in matches] == [(uid, REASON)]
                item["lookup"] = bool(matches)
            for client in ("claude-code", "codex"):
                name = f"lint-{client}-{i}-{k}-{kind}"
                intro = examine(state, view.repo, client, name)
                hook = examine(state, view.repo, client, name, (cmd, output))
                item[client] = dict(start=intro, returned=hook)
            yield item


def collect():
    refs = records("helm-confirm")
    rows = records("helm-routes")
    with tempfile.TemporaryDirectory(prefix="helm-hook-") as d:
        view = Workspace(Path(d).resolve(), REPO)
        for i in [0, 9, *INDICES]:
            entry = visit(view, i, rows[i])
            assert all(v == refs[i][k] for k, v in entry.items())
            if not i:
                stores, _ = register(view)
                for k in ("validation", "call"):
                    stores[k] = save(view, k, "confirmed")[0]
                continue
            if i == 9:
                assert (
                    acknowledge(view, stores["act"], entry["targets"]["error"]) == refs[i]["move"]
                )
                continue
            yield from fold(view, stores, i, entry)
            print(i, rows[i]["head"][:9], flush=True)


if __name__ == "__main__":
    assert sha(CLI) == BINARY and (PLUGIN / "context.md").is_file()
    a = list(collect())
    b = list(collect())
    for x, y in zip(a, b, strict=True):
        assert x == y, (x, y)
    lines(PAPER / "helm-hooks.jsonl", a)
