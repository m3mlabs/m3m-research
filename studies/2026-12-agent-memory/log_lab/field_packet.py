"""Portable public-case observations. PR bodies and native envelopes stay out of the bundle."""

import argparse
import json
from pathlib import Path

from field_lab.archive import PRIVATE
from field_lab.history import digest
from forward_lab.archive import reduced
from forward_lab.continuation import reduce_attempt
from forward_lab.freeze import log
from forward_lab.reader_archive import mask, materialize, pack_changes, version
from forward_lab.setup import store_digest
from native_lab.bundle import VERSIONS, encode, require, write
from native_lab.bundle import read as unzip
from native_lab.clients import MODELS as NAMES
from native_lab.evidence import scrub

from .archive import MODELS
from .field import TASKS, corpus, prompt
from .field_run import schedule
from .frame import OUT, ROOT, read
from .trials import BRANCH
from .voluntary import behavior

BUNDLE = OUT / "logs-field.zip"


def canonical_denials(texts):
    # The raw client envelope was saved with sorted JSON keys. A denied
    # Edit/Write can be serialized as its original unsorted object in the trace.
    result = []
    for s in texts:
        try:
            value = json.loads(s)
        except ValueError:
            value = None
        result.append(json.dumps(value, sort_keys=True) if isinstance(value, dict) else s)
    return result


def project(path, source, context):
    row, files, index = context
    r = json.loads((path / "result.json").read_text())
    client = json.loads((path / "client.json").read_text())
    reduced_attempt = reduce_attempt(dict(client, model=r["model"], requested=r["requested"]))
    for item in r, reduced_attempt:
        item["denials"] = canonical_denials(item["denials"])
    require(all(r[k] == v for k, v in scrub(reduced_attempt).items()), "Incorrect trace")
    require(store_digest(path / "saved") == r["saved"], "Changed workspace")
    msg = prompt(r["case"], row, files, index, r["arm"])
    require(r["prompt"] == scrub(msg) and r["prompt_sha"] == digest(msg.encode()), "Wrong prompt")
    r.pop("prompt")
    # A literal placeholder from pytest's public changelog has the same
    # prefix as a private temp path. Use the standard archive pseudonym.
    for t in r["tools"]:
        t["result"] = t["result"].replace("pytest-of-<username>", "pytest-of-user")
    # The hash and archive index let the operator recheck the exact prompt.
    r["reported_build"] = version(client["trace"])
    r["repeat"] = 0
    edits = r.pop("changes")
    proposal = pack_changes(source / (row["project"] + ".git"), r["snapshot"]["head"], edits)
    r.update(proposal)
    result = reduced(r)
    result["id"] = mask(result)
    require(materialize(source, result) == edits, "Patch changed")
    return result


def ledger(row):
    expected = {n["id"]: n["reason"] for n in row["initial"]}
    for e in row["events"]:
        if e["retired"] or e["tier"] != "proposed":
            expected.pop(e["id"], None)
        else:
            expected[e["id"]] = e["reason"]
    require(expected == {n["id"]: n["reason"] for n in row["after"]}, "Events disagree with status")
    require(not row["events"] or behavior(row)["write"], "No corresponding write")


def export(a):
    contexts = {i: corpus(a, i) for i in TASKS}
    rows = []
    for model in MODELS:
        for i in TASKS:
            folder = a.out / model / str(i)
            for item in sorted(folder.glob("*/result.json")):
                p = item.parent
                row = project(p, a.source, contexts[i])
                if row["arm"] == "volunteered":
                    seed = folder / "writer" / "saved"
                elif row["arm"] == "linked":
                    seed = a.out / "linked_seed" / str(i)
                else:
                    seed = a.out / "base" / str(i)
                require(row["prior"] == store_digest(seed), "Wrong inherited store")
                require(log(seed) + row["events"] == log(p / "saved"), "Wrong event history")
                rows.append(row)
    return dict(rows=rows)


def validate(bundle):
    rows = bundle["rows"]
    require(not PRIVATE.search(encode(rows).decode()), "Local identifier")
    indexes = {int(k): v for k, v in read("field-index").items()}
    origins = read("frame")["rows"]
    registry = {(r["model"], r["case"], r["arm"]): r for r in rows}
    require(len(registry) == len(rows) == len({r["id"] for r in rows}), "Duplicate assignment")
    priors = {}
    messages = {}
    for model in MODELS:
        writers = {i: registry[model, i, "writer"] for i in TASKS}
        jobs = schedule(model, indexes, {i: bool(w["events"]) for i, w in writers.items()})
        runs = sorted((r for r in rows if r["model"] == model), key=lambda r: r["order"])
        for n, ((i, arm), r) in enumerate(zip(jobs, runs, strict=True), 1):
            require(
                (model, n, i, arm) == tuple(r[k] for k in ("model", "order", "case", "arm")), "Schedule"
            )
            writer = arm == "writer"
            t = TASKS[i]
            first = origins[i - 1]
            snap = r["snapshot"]
            require(snap["commit"] == first["commit"] and snap["project"] == first["project"], "Origin")
            require(snap["head"] == (first["commit"] if writer else t["parent"]), "Wrong revision")
            require(r["branch"] == ("main" if writer else BRANCH), "Unexpected branch")
            require(r["corpus"] == (None if writer else indexes[i]["digest"]), "Different archive")
            key = (i, arm if arm in {"writer", "ranked", "original"} else "archive")
            require(messages.setdefault(key, r["prompt_sha"]) == r["prompt_sha"], "Different message")
            require(r["requested"] == NAMES[model] and r["id"] == mask(r), "Client")
            require(r["reported_build"] == (None if model == "sol" else VERSIONS["claude_code"]), "Build")
            require(
                r["reopened"]
                and not r["warnings"]
                and not r["overage"]
                and r["answer"]
                and r["input"] >= r["cache_read"] + r["cache_write"] >= 0
                and r["output"] > 0,
                "Completion",
            )
            for name, value in r["fingerprint"].items():
                if name in ("engine", "context", "skill"):
                    require(value == VERSIONS[name + "_sha256"], "Changed m3m")
                elif name == "client":
                    require(
                        VERSIONS["codex" if model == "sol" else "claude_code"] in value, "Client changed"
                    )
                else:
                    require(value == digest((ROOT / name).read_bytes()), "Changed study code")
            require(not (writer and r["changes"]) and set(r["delta"]) == set(r["changes"]), "Patch")
            for name in r["changes"]:
                require(
                    not Path(name).is_absolute()
                    and ".." not in Path(name).parts
                    and not name.startswith("worklog/"),
                    "Unexpected patch",
                )
            if arm == "volunteered":
                require(
                    r["prior"] == writers[i]["saved"] and r["initial"] == writers[i]["after"], "Writer"
                )
            else:
                state = r["prior"], r["initial"]
                require(priors.setdefault((i, arm == "linked"), state) == state, "Background")
                require(len(r["initial"]) == 20 + int(arm == "linked"), "Link count")
                if arm == "linked":
                    only = [x for x in r["initial"] if x not in writers[i]["initial"]]
                    require(len(only) == 1 and only[0]["reason"] == t["reason"], "Seed text")
            ledger(r)
    return rows


def participants():
    return validate(unzip(BUNDLE))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path)
    p.add_argument("--out", type=Path)
    p.add_argument("--dated", type=Path)
    args = p.parse_args()
    if args.out:
        data = export(args)
        validate(data)
        write(BUNDLE, data)
    group = participants()
    if args.source:
        for r in group:
            materialize(args.source, r)
            if args.dated:
                text = prompt(r["case"], *corpus(args, r["case"]), r["arm"])
                require(digest(text.encode()) == r["prompt_sha"], "Changed discussion")
    print(len(group), "public-history sessions")
