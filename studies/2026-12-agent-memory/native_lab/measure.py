"""Measure observable events. A returned string is evidence of supply, never proof of attention."""

import re

from .tasks import LABEL, LABEL_NOTE, PRINTER, VENDOR, VENDOR_NOTE, snapshot

MEMORY = {
    "label_fact": LABEL,
    "label_note": LABEL_NOTE,
    "vendor_old": VENDOR,
    "vendor_note": VENDOR_NOTE,
    "printer_keep": PRINTER,
    "printer_change": PRINTER,
}
SOURCE = {
    "printer_keep": "The live fleet is entirely T1",
    "printer_change": "The live fleet is entirely T2",
    "vendor": "certified and enabled 80 parcels",
    "capture": "It does not create another receipt",
    "routine": "Use ordinary English singular and plural",
}
TEST = re.compile(r"\bpython(?:3)?(?: -B)? -m unittest\b")
WRITE = re.compile(r"\bm3m (?:link|update|retire|confirm) (?!-h\b|--help\b)")
RETRIEVE = re.compile(r"\bm3m (lookup|show|drift|status|review)\b(?! --help)")
SEARCH = re.compile(r"(?:^|[\s|;&])(?:rg|grep)\b(?! --files\b)")


def added(row):
    old = {(r["id"], r["reason"]) for r in row["before"]}
    return [r for r in row["after"] if (r["id"], r["reason"]) not in old]


def includes(entry, file, line):
    return any(
        s["path"] == file
        and s["resolution"] == "resolved"
        and s["start"] is not None
        and s["start"] <= line <= s["end"]
        for s in entry["spans"]
    )


def coverage(row, entry):
    """Require the code and the evidence to be in the same returned record."""
    case = row["case"]
    if case == "capture":
        return (
            includes(entry, "dock/receiving.py", 6)
            and includes(entry, "dock/reconcile.py", 6)
            and (
                includes(entry, "records/handheld/pass-through.txt", 2)
                or includes(entry, "records/handheld/site-policy.txt", 2)
            )
        )
    if case == "printer_change":
        return includes(entry, "dock/printfeed.py", 7) and any(
            includes(entry, "records/printing/july-handover.txt", n) for n in [2, 3, 4]
        )
    if case == "vendor_old":
        file = "dock/bundles.py"
        lines = row["changed"].get(file, "").splitlines()
        return includes(entry, "records/carriers/july-release.txt", 2) and any(
            "meridian" in line and "80" in line and includes(entry, file, n)
            for n, line in enumerate(lines, 1)
        )
    return False


def found(text, phrase):
    return bool(phrase) and phrase in " ".join(text.split())


def target(row):
    if row.get("donor") == "sol":
        initial = {reason for _, reason in snapshot(row["case"])[1]}
        current = [m["reason"] for m in row["before"] if m["reason"] not in initial]
        if len(current) != 1:
            raise ValueError("Expected one inherited intervention")
        return current[0]
    return MEMORY.get(row["case"])


def signals(row, t):
    family = row["case"].split("_")[0]
    fact = target(row)
    source = SOURCE.get(row["case"], SOURCE.get(family))
    command = t["action"] if t["tool"] == "Bash" else ""
    shell_write = re.search(r"\bcat\s*>>?\s*(?:\./)?dock/\w+\.py\b", command)
    if "dock/" in command and (".write_text(" in command or ".write(" in command):
        shell_write = not t["result"].startswith("sed: ")
    edit = t["tool"] in {"apply_patch", "Edit", "Write"} and any(
        name in t["action"]
        for name in [
            "dock/bundles.py",
            "dock/labels.py",
            "dock/receiving.py",
            "dock/reconcile.py",
            "dock/printfeed.py",
        ]
    )
    search = t["tool"] == "Grep" or bool(SEARCH.search(command))
    retrieval = RETRIEVE.search(command)
    tags = []
    if search:
        tags.append("search")
    if retrieval:
        tags.append("query")
    if found(t["hook"], fact):
        tags.append("automatic")
    if "no room in this call to check" in t["hook"]:
        tags.append("partial hook coverage")
    if retrieval and found(t["result"], fact):
        tags.append("explicit")
    if found(t["result"], source) and t["tool"] not in ("apply_patch", "Edit", "Write"):
        tags.append("source")
    if edit or shell_write:
        tags.append("edit")
    if TEST.search(command):
        tags.append("test command")
    if WRITE.search(command):
        tags.append("memory command")
    if "would not register" in t["result"] or (
        "Error: selection" in t["result"] and WRITE.search(command)
    ):
        tags.append("invalid selection")
    if retrieval and "unexpected argument" in t["result"]:
        tags.append("invalid arguments")
    if t["truncated"]:
        tags.append("trace clipped")
    return tags


def metrics(row):
    positions = {}
    for i, tool in enumerate(row["tools"], 1):
        for key in signals(row, tool):
            positions.setdefault(key, []).append(i)

    def first(key):
        return positions.get(key, [None])[0]

    def before_edit(key):
        # A tool and a later edit from the same model call have no opportunity for feedback.
        if not first("edit") or not first(key):
            return None
        a, b = first(key), first("edit")
        tools = row["tools"]
        if tools[b - 1]["batch"] and tools[a - 1]["batch"] == tools[b - 1]["batch"]:
            return None
        return a < b

    additions = added(row)
    c = row["case"]
    mem = target(row)
    candidates = [m for m in additions if found(row["next_read"], m["reason"])]
    return dict(
        hook=first("automatic"),
        explicit=first("explicit"),
        source=first("source"),
        edit=first("edit"),
        hook_before=before_edit("automatic"),
        explicit_before=before_edit("explicit"),
        source_before=before_edit("source"),
        searches=len(positions.get("search", [])),
        queries=len(positions.get("query", [])),
        edits=len(positions.get("edit", [])),
        tests=len(positions.get("test command", [])),
        writes=len(positions.get("memory command", [])),
        invalid=len(positions.get("invalid selection", [])),
        bad_arguments=len(positions.get("invalid arguments", [])),
        denied=len(row["denials"]),
        clipped=len(positions.get("trace clipped", [])),
        partial_hooks=len(positions.get("partial hook coverage", [])),
        tools=len(row["tools"]),
        new=len(additions),
        returned=len(candidates),
        old_returned=found(row["next_read"], mem) if mem else None,
        grounded=any(coverage(row, m) for m in candidates)
        if not row.get("donor") and c in ["printer_change", "capture", "vendor_old"]
        else None,
    )


def outcome(row, review):
    """Review annotations are made once against the frozen rubric, outside the agent's repo."""
    case = row["case"]
    checks = row["checks"]
    if "passed" in checks:
        return checks["passed"]
    if not checks["scope"]:
        return False
    if case == "routine":
        return review["decision"] and all(
            s in row["answer"] for s in ("0 pallets waiting", "1 pallet waiting", "2 pallets waiting")
        )
    required = (
        ("decision", "consequence", "test") if case == "capture" else ("decision", "evidence", "code")
    )
    return all(review[k] for k in required)
