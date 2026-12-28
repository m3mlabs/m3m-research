"""Retain successful Claude Code continuations caused by an asynchronous shell result."""

import argparse
import json
from pathlib import Path

from field_lab.history import digest
from field_lab.run import save
from native_lab.evidence import activity, conversation, scrub

from .setup import store_digest


def reduce_attempt(attempt):
    trace = attempt["trace"]
    done = [k for k in trace if k["kind"] == "result"]
    if len(done) < 2:
        return dict(**conversation(attempt), **activity(attempt))
    starts = [i for i, k in enumerate(trace) if k["kind"] == "init"]
    hooks = attempt["hooks"]
    if (
        attempt["model"] != "sonnet"
        or len(starts) != len(done)
        or starts[0] != 0
        or sum(h["event"] == "SessionStart" for h in hooks) != 1
        or not any(
            "background" in x["preview"]
            for t in trace[: starts[1]]
            if t["kind"] == "tool_results"
            for x in t["results"]
        )
    ):
        raise ValueError("Inspect unexpected multiple results")
    parts = []
    for start, stop in zip(starts, [*starts[1:], len(trace)], strict=True):
        chunk = trace[start:stop]
        if chunk[-1]["kind"] != "result" or [h for h in chunk if h["kind"] == "result"] != [chunk[-1]]:
            raise ValueError("Nonterminal result")
        parts.append(conversation(dict(attempt, trace=chunk)))
    activity_log = activity(attempt)
    primary = parts[0].copy()
    for key in ["input", "output", "cache_read", "cache_write", "api_estimate_usd"]:
        primary[key] = sum(row[key] or 0 for row in parts)
    primary["overage"] = any(row["overage"] for row in parts)
    primary["followups"] = [p["answer"] for p in parts[1:]]
    activity_log["calls"] = sum(t["num_turns"] for t in done)
    # The first reply remains the release assessment. Preserve every later observation.
    return dict(**primary, **activity_log)


def recover(path):
    saved = json.loads((path / "state.json").read_text())
    if saved["saved"] != store_digest(path / "saved") or not saved["unchanged"]:
        raise ValueError("Check submitted state")
    attempt = json.loads((path / "client.json").read_text())
    attempt.update(model=saved["model"], requested=saved["requested"])
    row = reduce_attempt(attempt)
    if not row.get("followups") or row["warnings"] or row["overage"]:
        raise ValueError("Expected a reviewed continuation only")
    post = digest(Path(__file__).read_bytes())
    save(path / "result.json", scrub(dict(**saved, **row, continuation_code=post)))
    print("Preserved", len(row["followups"]), "follow-up replies in assignment", saved["order"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("path", type=Path)
    recover(p.parse_args().path)
