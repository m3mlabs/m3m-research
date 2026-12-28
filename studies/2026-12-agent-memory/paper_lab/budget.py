"""Read usage only. Never change plans, account permissions or overage settings."""

import json
import signal
import subprocess
import time
from pathlib import Path

from native_lab.clients import MODELS


def codex_usage():
    # Public app-server API, no provider credentials passed to the research client.
    proc = subprocess.Popen(
        ["codex", "app-server", "--listen", "stdio://", "--disable", "plugins", "--disable", "apps"],
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        stdin=subprocess.PIPE,
        text=True,
    )

    def request(n, method, params):
        print(json.dumps(dict(id=n, method=method, params=params)), file=proc.stdin, flush=True)
        for line in proc.stdout:
            row = json.loads(line)
            if row.get("id") == n:
                if "error" in row:
                    raise RuntimeError(row["error"].get("code"))
                return row["result"]
        raise RuntimeError("Unavailable limits")

    def fail(*args):
        raise TimeoutError("limits unavailable")

    prev = signal.signal(signal.SIGALRM, fail)
    try:
        signal.alarm(35)
        request(1, "initialize", dict(clientInfo=dict(name="research_meter", version="0.1")))
        print('{"method":"initialized"}', file=proc.stdin, flush=True)
        reply = request(2, "account/rateLimits/read", None)
        item = reply["rateLimits"]
        windows = [
            dict(
                minutes=item[k]["windowDurationMins"],
                used=item[k]["usedPercent"],
                reset=item[k]["resetsAt"],
            )
            for k in ["primary", "secondary"]
            if item.get(k)
        ]
        if not windows:
            raise RuntimeError("No usage response")
        return windows
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, prev)
        proc.terminate()
        proc.wait(timeout=5)


def claude_usage(trace):
    info = [r["rate_limit_info"] for r in trace if r["kind"] == "rate_limit_event"]
    if not info:
        return []
    last = info[-1]
    if last.get("isUsingOverage") or last.get("status") == "rejected":
        raise RuntimeError("Plan unavailable")
    return [
        dict(
            minutes={"seven_day": 10080, "five_hour": 300}.get(k, k),
            used=round(v.get("utilization", 0) * 100, 2),
            reset=v.get("resetsAt"),
        )
        for k, v in (last.get("unifiedWindows") or {}).items()
    ]


def usage(trace):
    data = [r.get("usage") or {} for r in trace if r["kind"] in ("result", "turn.completed")]
    if not data:
        return {}
    u = data[-1]
    if "cached_input_tokens" in u:
        read = u.get("cached_input_tokens", 0)
        write = u.get("cache_write_input_tokens", 0)
        fresh = u["input_tokens"] - read
    else:
        read = u.get("cache_read_input_tokens", 0)
        write = u.get("cache_creation_input_tokens", 0)
        fresh = u["input_tokens"]
    return dict(input=fresh, read=read, write=write, output=u["output_tokens"])


def guard(folder: Path, model, pct, trace=None):
    if MODELS[model].startswith("gpt-"):
        if trace is not None:
            return
        windows = codex_usage()
    else:
        if trace is None:
            return
        windows = claude_usage(trace)
        if not windows:
            raise RuntimeError("Cannot confirm subscription headroom")
    with (folder / f"{model}.meter").open("a") as f:
        print(json.dumps(dict(t=time.time(), windows=windows)), file=f, flush=True)
    print("plan", model, " ".join(f"{x['minutes']}m={x['used']}%" for x in windows), flush=True)
    if any(x["used"] >= pct for x in windows):
        raise SystemExit("Limit reached")
