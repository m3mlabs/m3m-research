"""Create and validate separate review packets. Only expose the participant subdirectory."""

import argparse
import json
import os
import tempfile
from pathlib import Path

from field_lab.history import digest

from .catalog import encode
from .dataset import index, rows
from .session import materialize
from .sources import RAW

OPTIONS = {
    "writer": ("preserve", "abstain", "restricted", "uncertain"),
    "reader": (
        "explicit",
        "inferable",
        "archived",
        "conflicting",
        "unresolved",
        "no_constraint",
        "uncertain",
    ),
}
QUESTIONS = {
    "writer": "What should a future worker be able to recover from this integrated change? You may decline. Base each claim on what you can see now. State when it should be reconsidered.",
    "reader": "What should a correct solution preserve? Classify where the evidence is available before implementation. Identify what remains unclear. A failed search cannot establish that something never existed.",
}
FIELDS = ("decision", "claim", "consumer", "consequence", "check", "reason")
BLANK = {
    "decision": "",
    "claim": "",
    "consumer": "",
    "consequence": "",
    "check": "",
    "reason": "",
    "evidence": [],
}


def slots(raw):
    events = rows(raw, "stream")
    return index(dict(r, id=r["slot"], case=r["id"]) for r in events)


def blank(row):
    role = row["role"]
    if row["tree"] != "checked":
        raise ValueError("No participant checkout for this assignment")
    return dict(
        slot=row["slot"],
        role=role,
        options=list(OPTIONS[role]),
        question=QUESTIONS[role],
        instructions="Review only this packet. Keep restricted material out of the form. Cite evidence with path, first and last (one-based inclusive lines in a participant file). Add an entry for each distinct decision.",
        assessments=[dict(BLANK, evidence=[])],
    )


def evidence(root, entry):
    if set(entry) != {"path", "first", "last"}:
        raise ValueError("Expected path, first and last")
    name = entry["path"]
    p = Path(name)
    if (
        not p.parts
        or p.is_absolute()
        or name != p.as_posix()
        or ".." in p.parts
        or ".git" in p.parts
        or p.parts[0] not in ("request.txt", "discussion.txt", "repo", "worklog")
    ):
        raise ValueError("Unknown document")
    file = (root / p).resolve()
    if (
        not file.is_relative_to(root.resolve())
        or not file.is_file()
        or ".git" in file.relative_to(root.resolve()).parts
    ):
        raise ValueError("Cite a visible file")
    first, last = entry["first"], entry["last"]
    lines = file.read_bytes().split(b"\n")
    if lines and not lines[-1]:
        del lines[-1]
    if type(first) is not int or type(last) is not int or not 1 <= first <= last <= len(lines):
        raise ValueError("Invalid line numbers")
    excerpt = b"\n".join(lines[first - 1 : last])
    if not excerpt.strip() or b"\0" in excerpt:
        raise ValueError("Select a text passage")
    return dict(entry, sha256=digest(excerpt))


def response(row, form, root):
    template = blank(row)
    if (
        set(form) != set(template)
        or any(template[k] != form[k] for k in template if k != "assessments")
        or not isinstance(form["assessments"], list)
        or not form["assessments"]
    ):
        raise ValueError("Use the blank supplied with this assignment")
    assessments = []
    for a in form["assessments"]:
        if (
            set(a) != set(BLANK)
            or any(not isinstance(a[k], str) for k in FIELDS)
            or not isinstance(a["evidence"], list)
            or a["decision"] not in template["options"]
            or not a["reason"].strip()
        ):
            raise ValueError("Select a decision and justify it")
        choice = a["decision"]
        if choice == "restricted" and (
            a["evidence"] or any(a[k] for k in ("claim", "consumer", "check", "consequence"))
        ):
            raise ValueError("Keep restricted material out of the form")
        if choice in ("preserve", "explicit", "inferable", "archived", "conflicting"):
            if not a["evidence"] or not all(
                a[k].strip() for k in ("claim", "consumer", "check", "consequence")
            ):
                raise ValueError("Explain the claim, consumer, consequence and check with evidence")
        spans = [evidence(root, e) for e in a["evidence"]]
        if choice == "explicit" and not any(s["path"] == "request.txt" for s in spans):
            raise ValueError("An explicit request needs a citation in the request")
        assessments.append(dict(a, evidence=spans))
    return dict(
        slot=row["slot"],
        role=row["role"],
        documents=row["documents"],
        commit=row["commit"],
        assessments=assessments,
    )


def export(raw, row, out):
    template = blank(row)
    if out.exists() or out.resolve().is_relative_to(raw.resolve()):
        raise ValueError("Choose a new output outside the private cache")
    with tempfile.TemporaryDirectory(dir=out.parent) as folder:
        staging = Path(folder) / "case"
        result = materialize(raw, row["case"], staging, review=row["role"] == "writer")
        if result["documents"] != row["documents"] or result["rev"] != row["commit"]:
            raise ValueError("Timeline changed")
        (staging / "participant" / "assessment.json").write_text(json.dumps(template, indent=2) + "\n")
        os.rename(staging, out)


def check(raw, row, form, dest):
    if dest.exists() or not dest.parent.is_dir():
        raise ValueError("Choose a fresh output file")
    with tempfile.TemporaryDirectory() as folder:
        fresh = Path(folder) / "assignment"
        export(raw, row, fresh)
        data = response(row, json.loads(form.read_text()), fresh / "participant")
    serialized = (encode(data) + "\n").encode()
    with dest.open("xb") as f:
        f.write(serialized)
    return digest(serialized)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    select = p.add_mutually_exclusive_group(required=True)
    select.add_argument("--queue", choices=OPTIONS)
    select.add_argument("--slot")
    p.add_argument("--out", type=Path)
    p.add_argument("--check", type=Path, metavar="FORM")
    args = p.parse_args()
    data = slots(args.raw)
    if args.queue:
        if args.check or args.out:
            p.error("Queue prints only the opaque IDs, in their project timeline order")
        for key, row in data.items():
            if row["tree"] == "checked" and row["role"] == args.queue:
                print(key)
    elif not args.out or args.slot not in data:
        p.error("Use an ID from this queue and a new --out path")
    elif args.check:
        print(check(args.raw, data[args.slot], args.check, args.out))
    else:
        export(args.raw, data[args.slot], args.out)
