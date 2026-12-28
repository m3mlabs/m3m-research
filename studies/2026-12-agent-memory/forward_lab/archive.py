"""Build a replayable redacted archive of earlier decisions, sealed before matching."""

import argparse
import json
import re
from pathlib import Path
from random import Random

from field_lab.archive import PRIVATE, public
from field_lab.history import digest, git
from native_lab.bundle import encode, read, require, write
from native_lab.clients import MODELS
from native_lab.evidence import scrub

from .continuation import reduce_attempt
from .freeze import log, token, validate_rows
from .reference import CHOICES
from .setup import ROOT, diff, sample, schedule
from .write import folder

OUT = ROOT / "results"
SEAL = "forward-seal.json"
RELEASE = "forward-writers.zip"
ORIGIN = "a4d3688"
SUPPLEMENT = "572c4b4"


def redact(value):
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items()}
    if isinstance(value, list):
        return [redact(v) for v in value]
    if not isinstance(value, str):
        return value
    text = re.sub(r"[^\s\"'\\]*m3m-case-[\w-]+", "<trial>", public(value))
    text = re.sub(r"(?:<tmp>|/(?:private/)?tmp)/forecast-study\.[\w-]+", "<study>", text)
    text = re.sub(r"toolu_[\w-]+", "<call>", text)
    text = text.replace("~/workplace/m3m-rl/.cache/forward-py/", "<test-environment>/")
    text = re.sub(
        r"<tmp>/m3m-saturation\.[\w-]+/\S+/yaml/serializer\.py", "<unrelated YAML package filename>", text
    )
    text = re.sub(r"registered by [\da-f-]{36}", "registered by <trial user>", text)
    text = re.sub(r"<trial>/[\w-]+/tasks/[\w-]+\.output", "<trial>/tasks/<background>", text)
    text = re.sub(r"(?:~|<tmp>)/\.cache/uv/archive-v0/[\w-]+/", "<dependency-cache>/", text)
    return text


def reduced(row):
    public_row = redact(
        {k: v for k, v in row.items() if k not in ("shell_failures", "seconds", "api_estimate_usd")}
    )
    for key in ("initial", "after", "prompt", "snapshot"):
        require(public_row.get(key) == row.get(key), "Review redaction in experimental state")
    require(not PRIVATE.search(encode(public_row).decode()), "Review remaining local identifier")
    return public_row


def verify_source(record, files):
    for name, value in record["fingerprint"].items():
        if name.endswith((".md", ".json", ".py")):
            if name not in files:
                files[name] = digest(git(ROOT, "show", ORIGIN + ":" + name))
            require(value == files[name], "Writer source drift")
    if record.get("followups"):
        expected = digest(git(ROOT, "show", SUPPLEMENT + ":forward_lab/continuation.py"))
        require(record.get("continuation_code") == expected, "Changed continuation handling")


def assemble(raw):
    rows = []
    for i, arm in [(i, arm) for i, _, arm in schedule()] + [(i, "checked") for i in sample()]:
        depot = folder(raw, i, arm)
        row = json.loads((depot / "result.json").read_text())
        if arm != "checked":
            attempt = json.loads((depot / "client.json").read_text())
            expected = reduce_attempt(dict(attempt, model=row["model"], requested=MODELS[row["model"]]))
            require(all(row[k] == v for k, v in scrub(expected).items()), "Trace summary changed")
        row["events"] = log(depot / "saved")[20:]
        rows.append(reduced(row))
    return dict(rows=rows)


def verify(data, seal, history=False):
    rows = data["rows"]
    require(not PRIVATE.search(encode(rows).decode()), "Archive contains identifiers")
    validate_rows(rows)
    require(seal["choices"] == digest(encode(CHOICES)), "Checked notes differ")
    require(
        seal["source"] == digest((ROOT / "forward_lab/reference.py").read_bytes()), "Wrong checked source"
    )
    files = {}
    for row, proof in zip(rows, seal["assignments"], strict=True):
        require(
            proof
            == dict(
                case=row["case"],
                arm=row["arm"],
                commitment=token(row),
                event_digest=digest(encode(row["events"])),
            ),
            "Incorrect sealed record",
        )
        require(all("id" in e and "kind" in e for e in row["events"]), "Unnamed event")
        if not row["events"]:
            require(row["initial"] == row["after"], "State changed without a logged event")
        state = {m["id"]: m["reason"] for m in row["initial"]}
        for e in row["events"]:
            if e["retired"] or e["tier"] != "proposed":
                state.pop(e["id"], None)
            else:
                state[e["id"]] = e["reason"]
        require(state == {m["id"]: m["reason"] for m in row["after"]}, "State and event log disagree")
        if row["arm"] == "checked":
            continue
        require(row["requested"] == MODELS[row["model"]], "Wrong client")
        require(
            row["input"] >= row["cache_read"] + row["cache_write"] >= 0 and row["output"] > 0,
            "Check usage",
        )
        if history:
            verify_source(row, files)
    return rows


def load(out=OUT, history=False):
    return verify(read(out / RELEASE), json.loads((out / SEAL).read_text()), history)


def code(row, note):
    return digest(encode([row["case"], row["arm"], note]))[:10]


def packet(rows):
    # Remove model, prompt, assignment and answer from judgments of saved content.
    data = [
        dict(case=row["case"], id=code(row, note), reason=note["reason"], spans=note["spans"])
        for row in rows
        if row["arm"] != "checked"
        for note in diff(row["initial"], row["after"])
    ]
    require(len({n["id"] for n in data}) == len(data), "Duplicate judgment code")
    Random(97491).shuffle(data)
    return data


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument("--collect", type=Path)
    p.add_argument("--packet", type=Path)
    p.add_argument("--history", action="store_true")
    a = p.parse_args()
    if a.collect:
        data = assemble(a.collect)
        verify(data, json.loads((a.out / SEAL).read_text()), a.history)
        write(a.out / RELEASE, data)
    rows = load(a.out, a.history)
    if a.packet:
        a.packet.write_text(json.dumps(packet(rows), ensure_ascii=False, indent=2) + "\n")
    print(
        "Verified", len(rows) - len(sample()), "assessments and", len(sample()), "independent decisions"
    )


if __name__ == "__main__":
    main()
