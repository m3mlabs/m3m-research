"""Export recoverable native evidence and a separate masked view for review."""

import argparse
import json
from pathlib import Path

from field_lab.archive import PRIVATE
from field_lab.history import digest
from forward_lab.archive import load
from forward_lab.freeze import log
from forward_lab.read import origins
from forward_lab.reader_archive import before, export, mask, materialize
from forward_lab.setup import store_digest
from native_lab.bundle import VERSIONS, encode, read, require, write
from native_lab.clients import MODELS as NAMES

from .archive import CASE, LINKED, MODELS, assignments, request, retrieval, schedule, worklog
from .frame import OUT, ROOT
from .trials import BRANCH, validate
from .voluntary import behavior


def filename(panel):
    return OUT / ("logs-" + panel + ".zip")


def orders(panel):
    for model in MODELS:
        if panel == "ordinary":
            for rep in (0, 1):
                yield model, rep + 1, CASE, "ranked", rep
            continue
        for k, (i, arm, rep) in enumerate(schedule(model), 1):
            if (panel == "capture") == (arm == "capture"):
                yield model, k, i, arm, rep


def check(bundle, panel):
    tasks = assignments()
    mapping = origins(load())
    require(not PRIVATE.search(encode(bundle).decode()), "Unexpected local identifier")
    require(bundle["panel"] == panel, "Wrong archive")
    source = mapping[CASE, "usual" if panel == "ordinary" else "asked"]
    require(bundle["index"]["body"] == source["answer"] + "\n", "Wrong review type")
    states = {}
    for (model, k, i, arm, rep), r in zip(orders(panel), bundle["rows"], strict=True):
        require(
            (model, k, i, arm, rep) == tuple(r[x] for x in ("model", "order", "case", "arm", "repeat")),
            "Changed assignment",
        )
        require(mask(r) == r["id"] and r["requested"] == NAMES[model], "Wrong participant")
        require(r["prompt"] == request(tasks[i], model, arm, bundle["index"]), "Prompt mismatch")
        require(r["snapshot"]["head"] == tasks[i]["parent"] and r["branch"] == BRANCH, "Wrong checkout")
        require(
            r["reopened"]
            and r["output"] > 0
            and r["input"] >= r["cache_read"] + r["cache_write"] >= 0
            and not r["overage"]
            and not r["warnings"]
            and r["answer"],
            "Incomplete session",
        )
        require(
            (model == "sol" and r["reported_build"] is None)
            or r["reported_build"] == VERSIONS["claude_code"],
            "Changed runtime",
        )
        require(set(r["changes"]) == set(r["delta"]), "Changed submission")
        for name in r["changes"]:
            require(
                not Path(name).is_absolute()
                and ".." not in Path(name).parts
                and not name.startswith("worklog/"),
                "Unexpected path",
            )
        validate(r["initial"], mapping, arm, i)
        if arm not in LINKED:
            require(r["prior"] == mapping[i, "usual"]["prior"], "Different background")
        else:
            require(states.setdefault(arm, r["initial"]) == r["initial"], "Seed mismatch")
        require(
            r["corpus"] == (bundle["index"]["digest"] if i == CASE and arm != "git" else None),
            "Bad worklog",
        )
        for name, value in r["fingerprint"].items():
            if name in ("context", "engine", "skill"):
                require(value == VERSIONS[name + "_sha256"], "Changed plugin")
            elif name == "client":
                require(
                    VERSIONS["codex" if model == "sol" else "claude_code"] in value, "Different harness"
                )
            else:
                require(digest((ROOT / name).read_bytes()) == value, "Trial code differs from frozen run")
        after = {n["id"]: n["reason"] for n in r["initial"]}
        for e in r["events"]:
            if e["retired"] or e["tier"] != "proposed":
                after.pop(e["id"], None)
            else:
                after[e["id"]] = e["reason"]
        require(after == {n["id"]: n["reason"] for n in r["after"]}, "Store disagrees with events")
        require(not r["events"] or behavior(r)["write"], "Unrecorded write")
    require(len({r["id"] for r in bundle["rows"]}) == len(bundle["rows"]), "Duplicate session")
    return bundle["rows"]


def participants(panel):
    return check(read(filename(panel)), panel)


def assemble(source, raw, panel):
    t = assignments()[CASE]
    reviews = origins(load())
    if panel == "ordinary":
        reviews = {(i, "asked"): row for (i, k), row in reviews.items() if k == "usual"}
    files = worklog(source / "click.git", reviews, t)
    index = retrieval(t, files)
    rows = []
    for model, k, *_ in orders(panel):
        path = raw / model / f"{k:02d}"
        row = export(path, source)
        saved = path / "saved"
        require(store_digest(saved) == row["saved"], "Store changed")
        events = log(saved)
        require(events[len(row["initial"]) :] == row["events"], "Missing persistence evidence")
        materialize(source, row)
        rows.append(row)
    bundle = dict(panel=panel, index=index, rows=rows)
    check(bundle, panel)
    return bundle


def selected(source, r):
    patch = materialize(source, r)
    fresh = behavior(r)["added"]
    notes = []
    for n in r["after"]:
        if n["id"] not in fresh:
            continue
        samples = []
        for span in n["spans"]:
            name = span["path"]
            doc = (
                patch[name]
                if name in patch
                else before(source / (r["snapshot"]["project"] + ".git"), r["snapshot"]["head"], name)
            )
            text = None
            if doc and span["resolution"] == "resolved":
                text = "\n".join(doc.splitlines()[span["start"] - 1 : span["end"]])
            samples.append(dict(**span, text=text))
        notes.append(dict(reason=n["reason"], locations=samples))
    return dict(case=r["case"], id=r["id"], delta=r["delta"], notes=notes)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", choices=("capture", "discovery", "ordinary"))
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--raw", type=Path)
    p.add_argument("--masked", type=Path)
    args = p.parse_args()
    if args.raw:
        write(filename(args.panel), assemble(args.source, args.raw, args.panel))
    records = participants(args.panel)
    for r in sorted(records, key=lambda r: r["id"]):
        if args.masked:
            args.masked.mkdir(exist_ok=True)
            (args.masked / (r["id"] + ".json")).write_text(json.dumps(selected(args.source, r)))
        else:
            materialize(args.source, r)
    print(len(records), "audited proposals")
