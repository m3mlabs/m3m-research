"""Replay two observed writer states into fresh coding jobs, holding project files constant."""

import argparse
import hashlib
import json
from pathlib import Path

from .clients import MODELS, run
from .evidence import conversation, records
from .measure import added
from .run import inputs, next_read, observe_world, save, tag
from .tasks import snapshot
from .world import trial

REQUEST = {
    "capture": (
        "The depot audit screen needs a combined manifest. Add combined_manifest(scans, uploads) "
        "in dock/reconcile.py. Return a list of the usual normalized records, one per delivered line. "
        "Prefer handheld scans, then fill gaps from the nightly upload. Preserve first-seen order "
        "within each feed. Keep both input lists intact. Include regression tests."
    ),
    "printer_change": (
        "Prepare the July 12 shipping release. People are complaining that their names are misspelled "
        "on printed labels. Preserve the spelling on sites where our production printers support it. "
        "Keep the public functions and the separate display behavior. Implement the change and add tests."
    ),
}

ORDER = {
    "sonnet": [
        ("capture", "sonnet"),
        ("printer_change", "sol"),
        ("capture", "sol"),
        ("printer_change", "sonnet"),
    ],
    "sol": [
        ("printer_change", "sonnet"),
        ("capture", "sol"),
        ("printer_change", "sol"),
        ("capture", "sonnet"),
    ],
}


def carry_tag():
    values = inputs()
    for name in ("carry.py", "later.py"):
        values[name] = hashlib.sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
    return tag(values)


def audit_key(rows):
    """Compare full reason text and all resolved anchors. Engine-generated IDs are world-local."""
    return sorted(
        (r["reason"], sorted((s["path"], s["start"], s["end"], s["resolution"]) for s in r["spans"]))
        for r in rows
    )


def span(s):
    if s["resolution"] != "resolved" or not s["start"]:
        raise ValueError("No replacement for an unresolved anchor")
    start, end = s["start"], s["end"]
    return s["path"] + ":" + str(start) + (f"-{end}" if end != start else "")


def restore(w, donor):
    if donor["head"] != w.head or donor["changed"] or donor["branch"] != "ops/july":
        raise ValueError("Handoff includes a code change or checkout mismatch")
    prior = w.facts()
    if audit_key(records(prior)) != audit_key(donor["before"]):
        raise ValueError("Initial memory mismatch")
    removed = {m["reason"] for m in donor["before"]} - {m["reason"] for m in donor["after"]}
    for item in prior["proposed"]["entries"]:
        if item["reason"] in removed:
            w.m3m("retire", item["id"], "--expect", item["token"])
    for item in added(donor):
        w.m3m("link", *[span(s) for s in item["spans"]], "--reason", item["reason"])
    status = w.facts()
    if audit_key(records(status)) != audit_key(donor["after"]):
        raise ValueError("Resulting memory mismatch")
    return status


def writer(branch, author, case):
    if author not in ORDER or case not in REQUEST:
        raise ValueError((author, case))
    x = json.loads((branch / author / case / "run.json").read_text())
    if x["model"] != author or x["case"] != case or x["fingerprint"] != tag(inputs()):
        raise ValueError("Unexpected writer")
    conversation(x)
    return dict(
        head=x["head"],
        changed=x["changed"],
        branch=x["branch"],
        before=records(x["before"]),
        after=records(x["after"]),
    )


def play(a, case, author):
    target = a.out / a.model / f"{case}-{author}"
    if (target / "run.json").exists():
        existing = json.loads((target / "run.json").read_text())
        if existing["fingerprint"] != carry_tag() or conversation(existing)["overage"]:
            raise ValueError("Inspect previous result before continuing")
        return
    target.mkdir(parents=True)
    files, links, _ = snapshot(case)
    donor = writer(a.branch, author, case)
    prompt = REQUEST[case]
    print("start", a.model, case, "writer", author, flush=True)
    with trial(a.cli.resolve(), None, files, links) as w:
        before = restore(w, donor)
        row = dict(
            model=a.model,
            requested=MODELS[a.model],
            donor=author,
            case=case,
            head=w.head,
            prompt=prompt,
            branch="ops/july",
            before=before,
            fingerprint=carry_tag(),
        )
        save(target / "start.json", row)
        row.update(run(w, a.model, a.plugin.resolve(), prompt, target / "trace.jsonl"))
        save(target / "response.json", row)
        row["changed"] = observe_world(w, files)
        row["next_read"] = next_read(w, case)
        row["after"] = w.facts(observer=True)
        row["diff"] = w.git("diff", "HEAD", "--", "dock", "records", "test_dock.py", "README.md")
        save(target / "run.json", row)
    usage = conversation(row)
    print(
        "complete",
        a.model,
        case,
        author,
        sorted(row["changed"]),
        usage["input"],
        usage["output"],
        flush=True,
    )
    if usage["overage"]:
        raise RuntimeError("Inspect provider status")


def main():
    parser = argparse.ArgumentParser()
    for key in ("out", "cli", "plugin", "branch"):
        parser.add_argument("--" + key, required=True, type=Path)
    parser.add_argument("--model", required=True, choices=ORDER)
    args = parser.parse_args()
    for case, author in ORDER[args.model]:
        play(args, case, author)


if __name__ == "__main__":
    main()
