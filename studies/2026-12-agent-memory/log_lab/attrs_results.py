"""Calibrate what was said in the ordinary reviews against the measured consumer."""

import argparse
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from field_lab.archive import PRIVATE
from field_lab.history import digest
from forward_lab.freeze import log
from forward_lab.reader_archive import mask, materialize
from forward_lab.setup import store_digest
from native_lab.bundle import VERSIONS, encode, require, write
from native_lab.bundle import read as unzip
from native_lab.clients import MODELS as NAMES

from . import field_packet
from .archive import MODELS
from .attrs_logs import CASE, assignment, authors, handoff
from .field import TASKS, corpus
from .field_score import grade
from .field_summary import measure
from .frame import OUT, ROOT, emit, read
from .measures import sheet
from .trials import BRANCH

BUNDLE = OUT / "logs-attrs.zip"


def collect(a):
    ctx = corpus(a, CASE)
    seed = a.out / "base" / str(CASE)
    rows = []
    with patch.object(field_packet, "prompt", handoff):
        for model in MODELS:
            for arm in assignment(model):
                path = a.out / model / str(CASE) / arm
                r = field_packet.project(path, a.source, ctx)
                require(log(seed) + r["events"] == log(path / "saved"), "Log delta")
                require(store_digest(seed) == r["prior"], "Different seed")
                rows.append(r)
    return rows


def validate(rows):
    require(len(rows) == 12 == len({r["id"] for r in rows}), "Expected twelve separate sessions")
    require(not PRIVATE.search(encode(rows).decode()), "Identifier")
    same = authors()["sol"]
    shared = {}
    for model in MODELS:
        attempts = [r for r in rows if r["model"] == model]
        for n, (arm, r) in enumerate(zip(assignment(model), attempts, strict=True), 1):
            require(
                (n, arm, CASE, NAMES[model])
                == tuple(r[k] for k in ["order", "arm", "case", "requested"]),
                "Schedule differs",
            )
            require(r["prior"] == same["prior"] and r["initial"] == same["initial"], "Changed store")
            require(shared.setdefault(arm, r["prompt_sha"]) == r["prompt_sha"], "Task changed")
            require(r["id"] == mask(r) and r["snapshot"]["head"] == TASKS[CASE]["parent"], "Checkout")
            require(
                r["branch"] == BRANCH and r["corpus"] == read("field-index")[str(CASE)]["digest"],
                "Archive",
            )
            require(r["reported_build"] == (None if model == "sol" else VERSIONS["claude_code"]), "Build")
            require(
                not (r["overage"] or r["warnings"])
                and r["answer"]
                and r["reopened"]
                and r["input"] >= r["cache_read"] + r["cache_write"] >= 0
                and r["output"] > 0,
                "Unexpected client",
            )
            for k, v in r["fingerprint"].items():
                if k in ("engine", "context", "skill"):
                    require(v == VERSIONS[k + "_sha256"], "Plugin changed")
                elif k == "client":
                    require(VERSIONS["codex" if model == "sol" else "claude_code"] in v, "Client changed")
                else:
                    require(v == digest((ROOT / k).read_bytes()), "Inputs changed")
            field_packet.ledger(r)
            require(set(r["changes"]) == set(r["delta"]), "Diff")
            for f in r["changes"]:
                require(
                    not Path(f).is_absolute()
                    and ".." not in Path(f).parts
                    and not f.startswith("worklog/"),
                    "Invalid patch",
                )
    require(len(set(shared.values())) == 4, "Interventions")
    return rows


def participants():
    return validate(unzip(BUNDLE)["rows"])


def aggregate(rows):
    result = {}
    for arm in sorted({r["arm"] for r in rows}):
        g = [r for r in rows if r["arm"] == arm]
        counters = Counter(
            item
            for r in g
            for item in ("passes", "later", "function", "instance", "call", "added", "regression")
            if r[item]
        )
        result[arm] = dict(n=len(g), **counters, models={r["model"]: r["later"] for r in g})
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--dated", type=Path)
    p.add_argument("--verify", action="store_true")
    p.add_argument("--grade", action="store_true")
    a = p.parse_args()
    if a.out:
        require(not a.verify, "Do not overwrite on verification")
        write(BUNDLE, dict(rows=validate(collect(a))))
    sessions = participants()
    context = corpus(a, CASE) if a.dated else None
    checks = {}
    for r in sessions:
        materialize(a.source, r)
        if context:
            task = handoff(CASE, *context, r["arm"])
            require(r["prompt_sha"] == digest(task.encode()), "Wrong review text")
        if a.grade:
            print(r["model"], r["arm"], flush=True)
            checks[r["id"]] = grade(a.source, r)
    if a.grade:
        emit("attrs-checks", checks, a.verify)
        metrics = measure(sessions, checks)
        sheet("attrs", metrics, a.verify)
        data = aggregate(metrics)
        emit("attrs-summary", data, a.verify)
        print(data)
    print(len(sessions), "diagnostics")
