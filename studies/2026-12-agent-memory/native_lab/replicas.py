"""Separate deployment check with real, independent clients. No model shell or hosted service."""

import argparse
import json
import subprocess
from pathlib import Path

from .carry import REQUEST, restore, writer
from .measure import added
from .run import next_read
from .tasks import PRINTER, snapshot
from .world import trial


def session_start(w):
    w.other["M3M_SESSION"] = "new-reader"
    payload = dict(
        cwd=str(w.observer), session_id="new-reader", hook_event_name="SessionStart", source="startup"
    )
    subprocess.run(
        [w.cli, "hook", "session-start", "--harness", "codex"],
        cwd=w.observer,
        env=w.other,
        input=json.dumps(payload),
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )


def probe(cli, server, case, donor, early):
    files, links, _ = snapshot(case)
    path = "dock/receiving.py" if case == "capture" else "dock/printfeed.py"
    reason = added(donor)[0]["reason"]

    def describe(value):
        matched = [name for name, claim in (("old", PRINTER), ("new", reason)) if claim in value]
        return "+".join(matched) or "neither"

    with trial(cli, server, files, links) as w:
        if early:
            session_start(w)
        restore(w, donor)
        if not early:
            session_start(w)
        # Even a diagnostic lookup can refresh the replica. Take the first hook sample first.
        first = describe(next_read(w, case))
        explicit = describe(w.m3m("lookup", path, observer=True))
        second = describe(next_read(w, case))
    return dict(
        case=case, start="before" if early else "after", first=first, lookup=explicit, repeat=second
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("cli", "server", "branch", "out"):
        p.add_argument("--" + key, type=Path, required=True)
    p.add_argument("--repeat", type=int, default=1)
    args = p.parse_args()
    rows = []
    for i in range(args.repeat):
        for case in REQUEST:
            donor = writer(args.branch, "sol", case)
            for early in (True, False):
                result = probe(args.cli.resolve(), args.server.resolve(), case, donor, early)
                rows.append(dict(run=i + 1, **result))
                print(rows[-1], flush=True)
    args.out.write_text(json.dumps(rows, indent=2) + "\n")
