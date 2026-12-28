"""Recover an asynchronous completion whose task metadata was clipped from stdout.

Do not rerun or replace the first answer. Restrict the exported record to the
initial response, the public tools, and a redacted account of the callback.
"""

import argparse
import json
from pathlib import Path

from field_lab.run import save
from native_lab.bundle import require
from native_lab.evidence import activity, conversation, scrub


def reviewed(attempt):
    trace = attempt["trace"]
    hooks = attempt["hooks"]
    ready = [j for j, t in enumerate(trace) if t["kind"] == "init"]
    done = [j for j, t in enumerate(trace) if t["kind"] == "result"]
    require(attempt["model"] == "sonnet" and len(ready) == len(done) == 2, "Not a reviewed continuation")
    require(ready == [0, done[0] + 1] and done[1] == len(trace) - 1, "Ambiguous boundaries")
    require(sum(h["event"] == "SessionStart" for h in hooks) == 1, "Unexpected second session")
    marker = trace[done[0]]["t"]
    jobs = [
        json.loads(h["result"])
        for h in hooks
        if h["t"] < marker
        and h.get("tool_name") == "Bash"
        and '"backgroundTaskId"' in h.get("result", "")
    ]
    require(len(jobs) == 1 and jobs[0]["backgroundTaskId"], "Missing background task")
    later = [h for h in hooks if h["t"] > marker]
    require(
        len(later) == 1
        and later[0]["tool_name"] == "Read"
        and jobs[0]["backgroundOutputPath"] in later[0]["input"],
        "Different continuation",
    )
    require(later[0]["result"].count("serializer.py") == 3, "Re-audit background output")
    parts = [
        conversation(dict(attempt, trace=trace[a : b + 1])) for a, b in zip(ready, done, strict=True)
    ]
    result = parts[0].copy()
    for k in ("input", "output", "cache_read", "cache_write", "api_estimate_usd"):
        result[k] = sum(row[k] or 0 for row in parts)
    result["overage"] = any(p["overage"] for p in parts)
    result["followups"] = [parts[1]["answer"]]
    events = activity(attempt)
    events["calls"] = sum(trace[j]["num_turns"] for j in done)
    require(len(events["denials"]) == 1 and "serializer.py" in events["denials"][0], "Check denied read")
    require(
        len(events["tools"]) == 9 and "find / " in events["tools"][4]["action"], "Check attempted search"
    )
    events["tools"][6]["action"] = "Read pending search output from the client task file"
    events["tools"][8]["action"] = "Read completed search output after the first answer"
    events["tools"][8]["result"] = "[Three host dependency paths removed. No library file contents.]"
    events["denials"] = ["Grep on a dependency outside the project was denied."]
    return dict(
        **result,
        **events,
        first_reply_after=8,
        exception="A shell search exceeded the requested checkout scope. Three dependency paths arrived after the graded answer. A subsequent source read was denied.",
    )


def recover(path):
    saved = json.loads((path / "state.json").read_text())
    require(
        (saved["case"], saved["arm"], saved["model"], saved["repeat"]) == (28, "asked", "sonnet", 0)
        and not saved["changes"],
        "Unexpected job",
    )
    attempt = json.loads((path / "client.json").read_text())
    attempt.update(model=saved["model"], requested=saved["requested"])
    row = reviewed(attempt)
    require(not row["warnings"] and not row["overage"], "Check session status")
    save(path / "result.json", scrub(dict(**saved, **row)))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    recover(p.parse_args().path)
