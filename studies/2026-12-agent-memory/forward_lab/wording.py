"""Control note count and locations on the Click task selected in the extension."""

import json
import shutil
from pathlib import Path

from field_lab.history import digest
from native_lab.bundle import require

from .archive import load
from .extension import collect, tasks
from .freeze import selection
from .read import origins, stamp
from .setup import ROOT, diff, store_digest, workspace
from .write import base, common, folder

CASE = 20
ARMS = ("specific", "general", "omit")
MODELS = ("sol", "sonnet")


def order(model):
    require(model in MODELS, "Unknown client")
    states = ARMS if model == "sol" else ARMS[::-1]
    for k in range(3):
        for pos, arm in enumerate(states[k:] + states[:k], 1):
            yield k, pos, arm


def reasons(mapping):
    agent = mapping[CASE, "asked"]
    notes = diff(agent["initial"], agent["after"])
    require(len(notes) == 2 and len(notes[0]["spans"]) == 2, "Wrong assignment")
    return dict(specific=notes[0]["reason"], general=mapping[CASE, "checked"]["choice"]["reason"]), notes[
        0
    ]["spans"]


def check(mapping, arm, observed):
    background = mapping[CASE, "usual"]["initial"]
    if arm == "omit":
        require(observed == background, "Changed omission")
        return
    texts, spans = reasons(mapping)
    extra = diff(background, observed)
    require(
        not diff(observed, background) and len(extra) == 1 and len(observed) == len(background) + 1,
        "Extra change",
    )
    require(extra[0]["spans"] == spans and extra[0]["reason"] == texts[arm], "Different content")


def setup(a):
    original = origins(load())
    texts, spans = reasons(original)
    prior = base(a.out, CASE)
    a.out = a.out / "wording"
    clean = base(a.out, CASE)
    if not clean.exists():
        shutil.copytree(prior, clean)
    require(store_digest(clean) == original[CASE, "usual"]["prior"], "Changed background")
    for arm, text in texts.items():
        path = folder(a.out, CASE, arm)
        start = path / "saved"
        marker = path / "identity.json"
        if not marker.exists():
            with workspace(a, CASE, saved=clean) as w:
                require(w.initial == original[CASE, "usual"]["initial"], "Initial mismatch")
                w.m3m("link", *[selection(s) for s in spans], "--reason", text)
                saved = w.save_store(start)
            with workspace(a, CASE, saved=start) as w:
                check(original, arm, w.initial)
                marker.write_text(json.dumps(dict(after=w.initial, saved=saved, snapshot=w.info)))
        row = json.loads(marker.read_text())
        check(original, arm, row["after"])
        original[CASE, arm] = row
    return original


def main():
    p = common()
    p.add_argument("--python", type=lambda x: Path(x).absolute())
    p.add_argument("--model", choices=MODELS)
    p.add_argument("--prepare", action="store_true")
    a = p.parse_args()
    mapping = setup(a)
    if a.prepare:
        print("Verified same two selections on both single statements")
        return
    if not a.model or not a.python:
        p.error("Select a client and Python interpreter")
    t = next(t for t in tasks() if t["case"] == CASE)
    fp = stamp(a)
    for name in [
        "forward_lab/extension.py",
        "forward_lab/wording.py",
        "results/forward-later.json",
        "notes/forward-wording.md",
    ]:
        fp[name] = digest((ROOT / name).read_bytes())
    for k, pos, arm in order(a.model):
        a.repeat = k
        collect(a, t, arm, pos, mapping, fp)


if __name__ == "__main__":
    main()
