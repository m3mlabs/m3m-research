"""File boundary and command allowlist for untrusted public tickets. Standalone PreToolUse."""

import json
import re
import sys
from pathlib import Path


def inside(root, value):
    path = (root / value).resolve()
    return path.is_relative_to(root) and not any(
        s in {".git", ".claude", ".codex", ".agents"} for s in path.relative_to(root).parts
    )


def allowed_command(text):
    # No substitution, interpolation, shell operators, newline, glob, redirects,
    # escaping, editor, network operation or project command.
    if not isinstance(text, str) or not re.fullmatch(r"[A-Za-z0-9_ ./@+^=:~-]{1,720}", text):
        return False
    if any(x.startswith(("/", "~")) or ".." in x or ".git" in x.lower() for x in text.split()):
        return False
    args = text.split()
    if len(args) < 2:
        return False
    executable, verb, *rest = args
    if executable == "git" and verb in ("diff", "log", "show", "status"):
        accepts = {
            "--",
            "-p",
            "--stat",
            "--short",
            "--oneline",
            "--name-status",
            "--name-only",
            "--no-patch",
            "--no-decorate",
            "-n",
            "--no-merges",
            "--first-parent",
            "--no-renames",
        }
        return all(
            (not x.startswith("-")) or x in accepts or re.fullmatch(r"(?:-n|-|--max-count=)[0-9]{1,3}", x)
            for x in rest
        )
    if executable == "m3m":
        items = [x for x in rest if x != "--json"]
        if verb == "status":
            return not items
        if len(items) != 1:
            return False
        value = items[0]
        if verb == "show":
            return bool(re.fullmatch(r"(?:m-)?[a-f0-9]{6,32}", value))
        if verb == "lookup":
            return bool(re.fullmatch(r"(?:\./)?[a-zA-Z0-9_][a-zA-Z0-9_./@+-]*(?::\d+(?:-\d+)?)?", value))
    return False


def permit(base, kind, params):
    if kind == "Bash":
        return allowed_command(params.get("command")) and not any(
            params.get(k) for k in ("dangerouslyDisableSandbox", "run_in_background")
        )
    if kind == "Skill":
        return params.get("skill") in ("m3m:m3m", "m3m")
    if kind not in ("Read", "Edit", "Write", "Grep", "Glob"):
        return False
    location = params.get("file_path", params.get("path", "."))
    if not isinstance(location, str):
        return False
    if kind == "Read" and (base / location).resolve().is_relative_to(
        base.parent / "m3m-plugin" / "skills" / "m3m"
    ):
        return True
    if not inside(base, location):
        return False
    if kind in ("Edit", "Write"):
        part = (base / location).resolve().relative_to(base)
        return (
            part.suffix == ".py"
            and not any(p.startswith(".") for p in part.parts)
            and "worklog" not in part.parts
            and "tests" not in part.parts
            and "test" not in part.parts
            and not part.name.startswith("test_")
            and part.name != "conftest.py"
        )
    if kind in ("Grep", "Glob"):
        glob = params.get("pattern" if kind == "Glob" else "glob", "")
        if not isinstance(glob, str) or glob.startswith(("/", "~")) or ".." in glob or ".git" in glob:
            return False
    return True


def main():
    decision = False
    try:
        msg = json.load(sys.stdin)
        decision = permit(Path(sys.argv[1]).resolve(), msg["tool_name"], msg["tool_input"])
    except (KeyError, ValueError, TypeError, RuntimeError, OSError):
        pass
    if not decision:
        info = "Only local source, worklog files, edits to production Python and simple read-only Git or m3m commands are available. CI runs separately."
        print(
            json.dumps(
                dict(
                    hookSpecificOutput=dict(
                        hookEventName="PreToolUse",
                        permissionDecision="deny",
                        permissionDecisionReason=info,
                    )
                )
            )
        )


if __name__ == "__main__":
    main()
