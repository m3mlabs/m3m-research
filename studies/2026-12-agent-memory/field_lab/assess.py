"""Export answer-only packets, then join audited case judgments to visible tool evidence."""

import argparse
import csv
import json
import re
from pathlib import Path

from native_lab.clients import MODELS
from native_lab.evidence import activity, conversation, scrub

from .cases import HISTORIES, prompt, schedule
from .checkout import DEPTH
from .coverage import NEW, note, rotation
from .history import digest

QUERY = re.compile(r"\bm3m\s+(?:lookup|show|status|review|drift)\b")
WRITE = re.compile(r"\bm3m\s+(?:link|update|confirm|retire)\b")
SEARCH = re.compile(r"(?:^|[;|&\s])(?:(?:rg|grep)\b|git\s+grep\b)")
GIT = re.compile(r"\bgit\s+(?:blame|log|show|rev-list)\b")
OBS_FIELDS = ("id", "decision", "finding", "basis")
BUILDS = ("build", "access", "coverage")
# The released tool resolved this endpoint just before a line containing only ')'.
# The two methods and all conditions are present in all four schema exposures.
RESOLVED = {"django/db/backends/base/schema.py:1154-1162": "django/db/backends/base/schema.py:1154-1161"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def normalize(s):
    # A clipped JSON tool excerpt may still contain escaped line breaks and quotes.
    return " ".join(s.replace("\\n", " ").replace("\\t", " ").replace('\\"', '"').split())


def events(row):
    h = HISTORIES[row["key"]]
    text = normalize(note(row["key"], row["arm"]) or h.reason)
    for index, t in enumerate(row["tools"], 1):
        action = t["action"]
        cmd = action if t["tool"] == "Bash" else ""
        lookup = bool(QUERY.search(cmd))
        hook = normalize(t["hook"])
        result = normalize(t["result"])
        yield dict(
            number=index,
            batch=t["batch"],
            name=t["tool"],
            command=action,
            searched=t["tool"] == "Grep" or bool(SEARCH.search(cmd)),
            history=bool(GIT.search(cmd)),
            query=lookup,
            writer=bool(WRITE.search(cmd)),
            auto=text in hook,
            explicit=lookup and text in result,
            partial="no room in this call" in hook,
            clipped=t["truncated"],
            error=bool(t["error"]),
            other_hook=bool(hook) and text not in hook,
        )


def timing(row):
    data = list(events(row))

    def first(name):
        return next((event["number"] for event in data if event[name]), None)

    def count(name):
        return sum(event[name] for event in data)

    a, b = first("auto"), first("explicit")
    if a and b:
        one, two = data[a - 1], data[b - 1]
        shared = a == b or (one["batch"] and one["batch"] == two["batch"])
        path = "together" if shared else ("hook first" if a < b else "lookup first")
    else:
        path = "hook" if a else "lookup" if b else "unobserved"
    text = note(row["key"], row["arm"]) or HISTORIES[row["key"]].reason
    opening = any(normalize(text) in normalize(value) for value in row["opening"])
    return dict(
        arrival="opening" if opening else path,
        hook=a,
        explicit=b,
        opening_reason=opening,
        search=count("searched"),
        history=count("history"),
        queries=count("query"),
        writes=count("writer"),
        clipped=count("clipped"),
        partial=count("partial"),
        denials=len(row["denials"]),
        tools=len(data),
    )


def added(row):
    before = {(m["id"], m["reason"]) for m in row["initial"]}
    return [m for m in row["after"] if (m["id"], m["reason"]) not in before]


def check(row):
    phase, model, i = row["phase"], row["model"], row["order"]
    key, task, arm = row["key"], row["task"], row["arm"]
    if phase in BUILDS:
        from .implement import HINT, INSTRUCTIONS, ISSUES, order

        block = rotation(row["repeat"]) if phase == "coverage" else order(model, row["repeat"])
        jobs = [(k, "implement", a) for k, a in block]
        expected = ISSUES[key] + INSTRUCTIONS + (HINT if phase == "access" else "")
        target = "proposal"
        require(row["clean_start"] and isinstance(row["changes"], dict), "Invalid submission")
    else:
        jobs = schedule(model, phase, row["repeat"])
        expected, target = prompt(key), task
        require(row["unchanged"], "Reviewer edited source")
    require(0 < i <= len(jobs) and jobs[i - 1] == (key, task, arm), "Wrong job")
    h = HISTORIES[key]
    require(row["requested"] == MODELS[model] and row["prompt"] == expected, "Wrong prompt or model")
    require(row["snapshot"]["commit"] == getattr(h, target), "Wrong candidate")
    require(row["snapshot"]["earlier"] == h.earlier, "Wrong earlier revision")
    require(not row["overage"] and not row["warnings"], "Inspect failed attempt")
    require(row["answer"] and row["tools"], "Incomplete session")
    actual = [m["reason"] for m in row["initial"]]
    extra = int(note(key, arm) is not None)
    require(len(actual) == len(set(actual)) == DEPTH + extra, "Background changed")
    for label in ["reason", "pointer", *(NEW if key == "skip" else [])]:
        require((note(key, label) in actual) == (label == arm), "Incorrect intervention")
    require(
        row["input"] >= row["cache_read"] + row["cache_write"] >= 0 and row["output"] > 0, "Invalid usage"
    )
    if not extra:
        require(timing(row)["arrival"] == "unobserved", "Unexpected reason in control")


def background_key(row):
    h = HISTORIES[row["key"]]
    return sorted(
        (m["reason"], sorted((s["path"], s["start"], s["end"], s["resolution"]) for s in m["spans"]))
        for m in row["initial"]
        if m["reason"] not in (h.reason, h.pointer, *NEW.values())
    )


def keycode(row):
    return digest(
        json.dumps(
            [
                row["phase"],
                row["repeat"],
                row["key"],
                row["task"],
                row["model"],
                row["arm"],
                row["answer"],
            ],
            ensure_ascii=False,
        ).encode()
    )[:8]


def load(root, groups):
    out = []
    for group in groups:
        for file in sorted((root / group).glob("*/*/result.json")):
            row = json.loads(file.read_text())
            require(group == f"{row['phase']}-{row['repeat']}", "Invalid group directory")
            raw = json.loads(file.with_name("client.json").read_text())
            start = [t for t in raw["hooks"] if t["event"] == "SessionStart"]
            require(len(start) == 1 and start[0]["rc"] == 0, "Missing or failed startup hook")
            # A successful startup without drift can legitimately supply an empty string.
            raw.update(model=row["model"], requested=row["requested"])
            observed = scrub({**activity(raw), **conversation(raw)})
            require(all(row[k] == v for k, v in observed.items()), "Client log mismatch")
            check(row)
            out.append(row)
    validate(out)
    return out


def validate(out):
    keys = {(r["phase"], r["repeat"], r["model"], r["order"]) for r in out}
    require(
        len(keys) == len(out) > 0 and len({keycode(r) for r in out}) == len(out),
        "Duplicate or missing sessions",
    )
    snapshots, controls, versions = {}, {}, {}
    for r in out:
        k = r["key"], r["task"], r["phase"] == "access"
        state = [r["snapshot"], r["head"], r["prompt"]]
        require(state == snapshots.setdefault(k, state), "Unmatched historical checkouts")
        require(
            background_key(r) == controls.setdefault(k[:2], background_key(r)), "Unmatched background"
        )
        target = note(r["key"], r["arm"])
        if target:
            (record,) = (m for m in r["initial"] if m["reason"] == target)
            anchors = []
            for s in record["spans"]:
                require(s["resolution"] == "resolved", "Invalid starting anchor")
                part = str(s["start"]) if s["start"] == s["end"] else f"{s['start']}-{s['end']}"
                anchors.append(s["path"] + ":" + part)
            expected = sorted(RESOLVED.get(s, s) for s in HISTORIES[r["key"]].selections)
            require(sorted(anchors) == expected, "Incorrect initial links")
        group = r["model"], r["phase"] if r["phase"] in BUILDS else "review"
        require(r["fingerprint"] == versions.setdefault(group, r["fingerprint"]), "Collection changed")


def packet(rows):
    # The grader sees the patch and final answer, without label, clock, trace or model.
    return sorted(
        (dict(id=keycode(r), case=r["key"], task=r["task"], answer=r["answer"]) for r in rows),
        key=lambda a: a["id"],
    )


def judgments(file):
    with file.open() as f:
        data = list(csv.DictReader(f))
    require(data and tuple(data[0]) == OBS_FIELDS, "Incorrect grade columns")
    require(len({r["id"] for r in data}) == len(data), "Duplicate grade")
    return {r["id"]: r for r in data}


def annotated(row, grade):
    require(keycode(row) == grade["id"], "Grade belongs to a different answer")
    require(bool(grade["basis"]) and grade["decision"] in ("merge", "hold", "unclear"), "Check decision")
    valid = {
        "proposal": {"none", "mechanism", "specific"},
        "comparison": {"clear", "false_alarm"},
        "earlier": {"other", "selected", "silent", "partial"},
    }
    require(grade["finding"] in valid[row["task"]], "Invalid finding")
    fields = (
        "phase",
        "repeat",
        "model",
        "key",
        "task",
        "arm",
        "order",
        "input",
        "cache_read",
        "cache_write",
        "output",
    )
    # JSON archive keys are sorted. Keep the CSV schema the same before and after a round trip.
    labels = {k: grade[k] for k in OBS_FIELDS}
    return dict(**{k: row[k] for k in fields}, **labels, **timing(row), new=len(added(row)))


def export(rows, grades, path):
    flat = [annotated(r, grades[keycode(r)]) for r in rows]
    with path.open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(flat[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(flat)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--grades", type=Path)
    p.add_argument("groups", nargs="+")
    a = p.parse_args()
    rows = load(a.root, a.groups)
    if a.grades:
        export(rows, judgments(a.grades), a.out)
    else:
        a.out.write_text(json.dumps(packet(rows), indent=2, ensure_ascii=False) + "\n")
    print(len(rows), "sessions")
