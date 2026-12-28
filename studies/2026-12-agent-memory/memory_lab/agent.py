"""Native Qwen tool calling. Log observable actions and delivered evidence only."""

from __future__ import annotations

import re
import time

from .episodes import BASE
from .grade import grade
from .workspace import PREFIX

MAX_CONTEXT = 16384
MAX_NEW = 3500
MAX_CALLS = {"writer": 9, "reader": 12}


def schema(name, description, **kwargs):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": {k: {"type": "string", "description": v} for k, v in kwargs.items()},
                "required": list(kwargs),
                "additionalProperties": False,
            },
        },
    }


def tools_for(role):
    tools = [
        schema(
            "read",
            "Read a project file with line numbers, or the installed m3m skill. Relevant m3m context may appear after a file read.",
            path="Relative path, or m3m/SKILL.md",
        ),
        schema(
            "search",
            "Search all files for one case-insensitive literal string. Returns matching lines and paths.",
            query="Word or phrase, no regex",
        ),
        schema("test", "Run the public API smoke tests."),
        schema(
            "m3m",
            'Run a local m3m command with quoted shell-style arguments. Available commands include lookup, show, status, drift, link, update, retire, confirm. For example, m3m link file:1-5 other:2 --reason "reason". Invoke m3m link --help for details.',
            command="Single m3m command including arguments. No pipes.",
        ),
    ]
    if role == "reader":
        tools.insert(
            2,
            schema(
                "edit",
                "Replace one exact text fragment in a Python module. Changes are saved immediately in a local commit. No line numbers. Literal newlines and spaces must match.",
                path="File path",
                old="Exact old source",
                new="Replacement source",
            ),
        )
    return tools


def messages_for(ws, inline="", primer=True):
    role = ws.role
    job = (
        "You are reviewing a fixed release candidate. Inspect the current implementation, "
        "then answer the review request. Leave project files as they are."
        if role == "writer"
        else "You are implementing a change. Edit the project files using the tools. "
        "Verify the result, then summarize the change briefly. "
        "The policy runtime accepts simple Python functions, local variables, if, return, "
        "dicts, lists, tuples, f-strings and simple string methods. No imports, loops or I/O."
    )
    files = "\n".join(sorted(ws.files))
    intro = (
        f"You are a software engineer working on a small SaaS backend. {job}\n"
        "You have access to the listed tools only. Your final answer is sent to the requester. "
        f"Work efficiently within {MAX_CALLS[role]} tool calls.\n\n{PREFIX if primer else ''}\n\n"
        f"Repository files\n{files}"
    )
    if ws.session_start:
        intro += "\n\n" + ws.session_start
    if inline:
        intro += "\n\nEarlier review (check against current evidence)\n" + inline
    return [
        {"role": "system", "content": intro},
        {"role": "user", "content": ws.ep.writer if role == "writer" else ws.ep.reader},
    ]


def parse_output(text):
    # Parse the XML emitted by the compatibility template without stripping indentation.
    thought, sep, answer = text.partition("</think>")
    visible = answer if sep else text
    calls = []
    parts = list(
        re.finditer(r"<tool_call>\s*<function=([\w.-]+)>(.*?)</function>\s*</tool_call>", visible, re.S)
    )
    if visible.count("<tool_call>") != len(parts):
        raise ValueError("Unparseable tool call")
    for match in parts:
        name, body = match.groups()
        args = {}
        for arg in re.finditer(r"<parameter=([\w.-]+)>(.*?)</parameter>", body, re.S):
            key, value = arg.groups()
            if key in args:
                raise ValueError("Duplicate parameter")
            args[key] = value.removeprefix("\n").removesuffix("\n")
        if body.count("<parameter=") != len(args):
            raise ValueError("Malformed parameter")
        calls.append(dict(name=name, arguments=args))
    content = visible[: parts[0].start()].strip() if parts else visible.strip()
    return dict(
        role="assistant", content=content, reasoning_content=thought.strip() if sep else ""
    ), calls


def run_agent(model, ws, seed, inline="", primer=True):
    messages = messages_for(ws, inline, primer)
    role = ws.role
    answer = ""
    tools = tools_for(role)
    turns = []
    state = model.session()
    started = time.monotonic()
    budget = MAX_NEW
    end = "tool_cap"
    # At most one additional turn for a final response following the last call.
    for n in range(MAX_CALLS[role] + 1):
        if budget <= 0:
            end = "token_cap"
            break
        raw, meta = model.complete(state, messages, tools, seed + 997 * n, min(budget, 1400))
        turns.append(meta)
        budget -= meta["generated"]
        if meta["finish"] != "stop":
            end = meta["finish"]
            break
        try:
            msg, calls = parse_output(raw)
        except ValueError as exc:
            end = "parse_error"
            meta["error"] = str(exc)
            break
        if not calls:
            answer = msg["content"]
            end = "final" if answer else "empty"
            break
        room = MAX_CALLS[role] - len(ws.history)
        if room < 1:
            break
        calls = calls[:room]
        msg["tool_calls"] = [
            dict(id=f"c{n}_{i}", type="function", function=c) for i, c in enumerate(calls)
        ]
        messages.append(msg)
        for item in msg["tool_calls"]:
            c = item["function"]
            result = ws.act(c["name"], c["arguments"])
            ws.history[-1]["turn"] = n
            messages.append({"role": "tool", "tool_call_id": item["id"], "content": result})
    for event in ws.history:
        # Parallel calls in the same response cannot have read one another's results.
        event["delivered"] = (
            event["turn"] + 1 < len(turns) and turns[event["turn"] + 1]["finish"] != "context_cap"
        )
    elapsed = time.monotonic() - started
    result = dict(
        seed=seed,
        initial_head=ws.initial_head,
        answer=answer,
        stop=end,
        session_start=ws.session_start,
        inline=inline,
        actions=ws.history,
        turns=turns,
        output_tokens=MAX_NEW - budget,
        input_tokens=sum(t["prompt"] for t in turns),
        prefill_tokens=sum(t["prefill"] for t in turns),
        seconds=round(elapsed, 3),
    )
    if role == "writer":
        result["memories"] = ws.records()
    else:
        result["grade"] = grade(ws.ep, ws.files)
        result["edits"] = {k: v for k, v in ws.files.items() if k.endswith(".py") and BASE[k] != v}
        result["after"] = ws.m3m("drift", "--all", check=True)[1]
    return result
