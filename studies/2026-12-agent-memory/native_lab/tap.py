"""Record the public side of m3m and forward its hook output unchanged."""

import json
import re
import subprocess
import sys
import time
from pathlib import Path


def scrub(value):
    text = str(value).replace(str(Path.home()), "~")
    text = re.sub(r"/(?:private/)?(?:tmp|var/folders)/[^\s\n'\"]+/repo/", "", text)
    text = re.sub(r"/Users/[^/\s]+/", "~/", text)
    text = re.sub(r"(?i)(?:sk-|Bearer )[a-z0-9_./+-]{12,}", "[redacted]", text)
    return text


def main():
    conf = json.loads(Path(sys.argv[1]).read_text())
    data = json.load(sys.stdin)
    kind = data["hook_event_name"]
    base = dict(t=time.time(), event=kind)
    for key in ("tool_name", "tool_use_id", "model", "status", "token_usage"):
        if key in data:
            base[key] = data[key]
    if "tool_input" in data:
        base["input"] = scrub(json.dumps(data["tool_input"], ensure_ascii=False))[:5000]
    if "tool_response" in data:
        base["result"] = scrub(json.dumps(data["tool_response"], ensure_ascii=False))[:6000]
    if kind == "PostToolUseFailure":
        base["failure"] = scrub(data.get("error", ""))[:900]
    out = ""
    if kind in {"SessionStart", "PostToolUse"}:
        env = conf["env"]
        verb = "session-start" if kind == "SessionStart" else "read"
        result = subprocess.run(
            [conf["cli"], "hook", verb, "--harness", conf["harness"]],
            cwd=conf["repo"],
            env=env,
            input=json.dumps(data),
            text=True,
            capture_output=True,
        )
        out = result.stdout
        base.update(rc=result.returncode, hook=scrub(out)[:8000])
        if result.stderr:
            base["error"] = scrub(result.stderr)[:500]
    payload = (json.dumps(base, ensure_ascii=False) + "\n").encode()
    with open(conf["events"], "ab", buffering=0) as stream:
        stream.write(payload)
    sys.stdout.write(out)


if __name__ == "__main__":
    main()
