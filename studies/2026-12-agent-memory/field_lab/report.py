"""One self-contained, offline report. Load only checked, de-identified observations."""

import argparse
import csv
import json
from dataclasses import asdict
from pathlib import Path

from .archive import OUT, verify_files
from .assess import added, events, keycode, require, timing
from .calendar import counts
from .cases import HISTORIES, REPOSITORIES
from .coverage import NEW, note
from .exposure import progress
from .grade import fingerprint
from .guard import CASE, variant


def evidence(row, bundle):
    code = keycode(row)
    text = note(row["key"], row["arm"])
    keep = (
        "model",
        "phase",
        "arm",
        "task",
        "repeat",
        "key",
        "answer",
        "prompt",
        "snapshot",
        "denials",
        "input",
        "cache_read",
        "cache_write",
        "output",
        "opening",
        "commentary",
        "order",
    )
    tools = []
    for e, t in zip(events(row), row["tools"], strict=True):
        flags = [
            key
            for key in (
                "searched",
                "history",
                "auto",
                "explicit",
                "writer",
                "query",
                "partial",
                "error",
                "clipped",
            )
            if e[key]
        ]
        tools.append(
            dict(
                tool=t["tool"],
                batch=t["batch"],
                flags=flags,
                command=t["action"],
                result=t["result"],
                hook=t["hook"],
                error=t["error"],
            )
        )
    return dict(
        **{k: row[k] for k in keep},
        id=code,
        audit=bundle["judgments"].get(code),
        grade=bundle["checks"]["results"].get(code),
        flow=progress(row),
        metrics=timing(row),
        tools=tools,
        added=added(row),
        net=len(row["after"]) - len(row["initial"]),
        target=text,
        after=next((m["spans"] for m in row["after"] if m["reason"] == text), []),
    )


def calendar(path):
    with path.open() as stream:
        data = list(csv.DictReader(stream))
    for item in data:
        for name in ("files", "added"):
            item[name] = int(item[name])
        item["different_author"] = item["different_author"] == "True"
    return counts(data)


def payload(bundle, folder):
    guard = json.loads((folder / "field-guard.json").read_text())
    (target,) = (r for r in bundle["rows"] if keycode(r) == CASE)
    require(guard["assignment"] == CASE, "Guard identity")
    for mode, result in guard["results"].items():
        require(
            result["submission"] == fingerprint(variant(target["changes"], mode)), "Check guard patch"
        )
    cases = {
        key: dict(**asdict(h), url="https://github.com/" + REPOSITORIES[h.project])
        for key, h in HISTORIES.items()
    }
    return dict(
        cases=cases,
        guard=guard,
        extended=json.loads((folder / "field-extended.json").read_text()),
        calendar=calendar(folder / "field-calendar.csv"),
        extra=NEW,
        witness=json.loads((folder / "field-witness.json").read_text()),
        rows=[evidence(r, bundle) for r in bundle["rows"]],
        licenses=bundle["licenses"],
    )


def render(data):
    template = OUT.parent / "templates" / "field.html"
    text = template.read_text()
    require(text.count("{{OBSERVATIONS}}") == 1, "Template must include one data slot")
    body = json.dumps(data, ensure_ascii=False, separators=(",", ":"), sort_keys=True).replace(
        "<", r"\u003c"
    )
    return text.replace("{{OBSERVATIONS}}", body)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=OUT)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    output = args.out / "field.html"
    built = render(payload(verify_files(args.out), args.out))
    if args.check:
        require(output.read_text() == built, "Stale HTML")
    else:
        output.write_text(built)
    print("Verified" if args.check else "Built", output)
