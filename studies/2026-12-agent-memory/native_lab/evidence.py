"""Reduce a native run to visible evidence. Never include credentials, account data or reasoning."""

import json
import re
from pathlib import Path

from .clients import MODELS
from .tasks import snapshot


def clean(text):
    # A tool can print the directory, including its random macOS temporary path.
    text = re.sub(r"/(?:private/)?(?:var/folders/[^/]+/[^/]+/T|tmp)/m3m-case-[\w-]+/repo\b", ".", text)
    text = re.sub(r"/(?:private/)?(?:var/folders/[^/]+/[^/]+/T|tmp)/m3m-case-[\w-]+", "<trial>", text)
    text = re.sub(r"/(?:private/)?var/folders/[^/]+/[^/]+/(?:T|C)/?", "<tmp>/", text)
    text = re.sub(r"(?m)^([ld\-][rwxst\-]{9}[@+]?\s+\d+\s+)\S+(\s+\S+\s+\d+\s+)", r"\1owner\2", text)
    text = re.sub(r"(?i)(?:sk-|bearer )[a-z0-9_.+/-]{12,}", "[removed]", text)
    return re.sub(r"/Users/[^/\s]+/", "~/", text)


def scrub(obj):
    if isinstance(obj, dict):
        return {k: scrub(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [scrub(v) for v in obj]
    return clean(obj) if isinstance(obj, str) else obj


def conversation(run):
    turns = run["trace"]
    terminal = [t for t in turns if t["kind"] in ("result", "turn.completed")]
    if len(terminal) != 1 or terminal[0].get("is_error") or run["rc"]:
        raise ValueError("Incomplete session. Retain and review this attempt separately.")
    models = {t.get("model") for t in turns + run["hooks"]} - {None, "<synthetic>"}
    if models != {MODELS[run["model"]]} or run["requested"] not in models:
        raise ValueError(f"Unexpected model mapping {models}")
    done = terminal[0]
    usage = done["usage"]
    if done["kind"] == "result":
        read = usage["cache_read_input_tokens"]
        write = usage["cache_creation_input_tokens"]
        total = usage["input_tokens"] + read + write
        answer = done["result"]
    else:
        read = usage["cached_input_tokens"]
        write = usage.get("cache_write_input_tokens", 0)
        total = usage["input_tokens"]
        answer = [e["text"] for e in turns if e["kind"] == "agent_message"][-1]
    if total < read or not answer:
        raise ValueError("Missing usage or answer")
    rate = [t["rate_limit_info"]["isUsingOverage"] for t in turns if t["kind"] == "rate_limit_event"]
    return dict(
        answer=answer,
        input=total,
        cache_read=read,
        cache_write=write,
        output=usage["output_tokens"],
        api_estimate_usd=done.get("total_cost_usd"),
        overage=any(rate) if rate else None,
    )


def decoded(value):
    try:
        return json.loads(value)
    except json.JSONDecodeError:
        return value


def render(value):
    return value if isinstance(value, str) else json.dumps(value, ensure_ascii=False)


def hook_event(item):
    action = decoded(item.get("input", ""))
    result = decoded(item.get("result", ""))
    if isinstance(result, dict):
        if "stdout" in result:
            result = result["stdout"] + "\n" + result.get("stderr", "")
        elif "content" in result:
            result = result["content"]
        elif isinstance(result.get("file"), dict):
            result = result["file"].get("content", result)
    if isinstance(action, dict):
        if "command" in action:
            action = action["command"]
        elif item["tool_name"] == "Read" and len(action) == 1:
            action = action["file_path"]
    automatic = decoded(item.get("hook", ""))
    if isinstance(automatic, dict):
        automatic = automatic["hookSpecificOutput"]["additionalContext"]
    return dict(
        tool=item["tool_name"],
        action=render(action),
        result=render(result).strip(),
        hook=automatic,
        error=item.get("error") or item.get("failure"),
        truncated=any(
            len(item.get(k, "")) >= n for k, n in [("input", 5000), ("result", 6000), ("hook", 8000)]
        ),
    )


def activity(run):
    """Codex request groups show concurrent calls. Claude events have no trusted batch boundary."""
    starts = [k["t"] for k in run["hooks"] if k["event"] == "PreModelRequest"]
    denials = []
    actions = []
    comments = []
    for item in run["hooks"]:
        if item["event"] not in ("PostToolUse", "PostToolUseFailure"):
            continue
        action = hook_event(item)
        action["batch"] = sum(t < item["t"] for t in starts) or None
        actions.append((item["t"], action))
    for t in run["trace"]:
        if t["kind"] == "response":
            comments.extend((t["t"], p["text"]) for p in t["visible"] if p["type"] == "text")
        elif t["kind"] == "agent_message":
            comments.append((t["t"], t["text"]))
        elif t["kind"] == "result":
            for refusal in t["permission_denials"] or []:
                inp = refusal["tool_input"]
                denials.append(inp.get("command", render(inp)))
        elif t["kind"] == "command_execution" and (
            "denied by sandbox" in t["output"].lower() or t["exit_code"] is None
        ):
            denials.append(t["command"])
    actions.sort(key=lambda pair: pair[0])
    # No release of absolute timestamps or provider session IDs. Preserve event order and ties.
    speech = [dict(after=sum(z < t for z, _ in actions), text=msg) for t, msg in comments[:-1]]
    return dict(
        tools=[a for _, a in actions],
        opening=[
            item["hook"] for item in run["hooks"] if item["event"] == "SessionStart" and item.get("hook")
        ],
        commentary=speech,
        denials=list(dict.fromkeys(denials)),
        shell_failures=[
            dict(command=t["command"], code=t["exit_code"], output=t["output"][:200])
            for t in run["trace"]
            if t["kind"] == "command_execution" and t["exit_code"] != 0
        ],
        calls=len(starts) or run["trace"][-1].get("num_turns"),
        warnings=[
            t["message"]
            for t in run["trace"]
            if t["kind"] == "error" and "hook-trust" not in t["message"]
        ],
    )


def records(status):
    return [
        dict(
            id=m["id"][:8],
            reason=m["reason"],
            spans=[
                {k: v for k, v in s.items() if k in ("path", "start", "end", "resolution", "drifted")}
                for s in m["sides"]
            ],
        )
        for m in status["proposed"]["entries"]
    ]


def project(file):
    file = Path(file)
    run = json.loads(file.read_text())
    expected = snapshot(run["case"])
    if (
        not run.get("donor")
        and not run.get("wording")
        and (
            run["prompt"] != expected[2]
            or sorted(m["reason"] for m in records(run["before"])) != sorted(m[1] for m in expected[1])
        )
    ):
        raise ValueError("Prompt or inherited reasons changed")
    return scrub(
        dict(
            **{
                k: run[k]
                for k in (
                    "model",
                    "requested",
                    "case",
                    "prompt",
                    "head",
                    "seconds",
                    "fingerprint",
                    "next_read",
                    "changed",
                    "diff",
                )
            },
            branch=run.get("branch", "main"),
            donor=run.get("donor"),
            wording=run.get("wording"),
            before=records(run["before"]),
            after=records(run["after"]),
            checks=json.loads(file.with_name("checks.json").read_text()),
            extra=json.loads(file.with_name("sensitivity.json").read_text()),
            **conversation(run),
            **activity(run),
        )
    )
