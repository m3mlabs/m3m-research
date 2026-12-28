"""Rebuild the follow-up archive from local synthetic traces and private-study totals."""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from . import arrival, contrast, incident, rewards, sensitivity, sequence, validate
from .run import read, save
from .workspace import ROOT

# The historical reviews include private code and reason excerpts. Only the
# aggregate files listed here may enter the portable study.
UPKEEP = "summary.json labels.json disposition.json blind.json blank.json"
INCLUDE = {
    "backend": "comparison.json preflight.json",
    "countdown": "comparison.json",
    "pointer": "comparison.json lengths.json",
    "interactions": "comparison.json decisions.csv",
    "upkeep": UPKEEP,
    "upkeep-pooled": UPKEEP + " comparison.json",
    "guidance": "comparison.json rollouts.csv labels.json clauses.json blind.json source.json blank.json",
    "history": "summary.json",
    "history-pooled": "summary.json comparison.json",
    "repair": "summary.json",
    "runtime": "vlm.json lm.json agreement.json",
}


def stage(source, root):
    validate.unpack(source / "pilot.zip", root, {"pilot"})
    shutil.copyfile(source / "clauses.json", root / "clauses.json")
    for name, extras in INCLUDE.items():
        src, dst = source / name, root / name
        dst.mkdir()
        names = extras.split()
        if name in validate.EXPECTED:
            rows = sorted(p.name for p in src.glob("??-*.json"))
            if len(rows) != validate.EXPECTED[name]:
                raise ValueError(f"Missing or extra rollout in {name}")
            names += ["manifest.json", *rows]
        for filename in names:
            shutil.copyfile(src / filename, dst / filename)


def portable(path):
    if path.parent.name in validate.HISTORICAL:

        def numeric(value):
            if isinstance(value, dict):
                return all(numeric(v) for v in value.values())
            if isinstance(value, list):
                return all(numeric(v) for v in value)
            return value is None or isinstance(value, (int, float))

        if not numeric(read(path)):
            raise ValueError("Only numeric aggregates can leave the historical panel")
    data = path.read_bytes()
    for pattern in (
        b"/Users/",
        b"/private/",
        b"/var/folders",
        b"<think>",
        b"reasoning_content",
        b"ghp_",
        b"github_pat_",
        b"Bearer ",
        b"BEGIN OPENSSH",
    ):
        if pattern in data:
            raise ValueError(f"Review unexpected content in {path.name}")
    return data


def pack(source, out):
    """Regrade the two archives together before replacing any output."""
    if not __debug__:
        raise RuntimeError("Run without -O to enable consistency checks")
    with TemporaryDirectory() as folder:
        staging = Path(folder)
        root = staging / "unpacked"
        root.mkdir()
        stage(source, root)
        save(root / "resources.json", validate.resources(root))
        facts = root / "facts"
        arrival.export(root, facts)
        sequence.export(root, facts)
        incident.build(root)
        rewards.export(root, facts)
        contrast.build(root, root / "contrast.html")
        save(facts / "sensitivity.json", sensitivity.analyze(root))
        with ZipFile(staging / "controls.zip", "w") as z:
            for f in sorted(root.rglob("*")):
                rel = f.relative_to(root)
                if f.is_file() and rel.parts[0] not in ("pilot", "clauses.json"):
                    z.writestr(
                        ZipInfo(rel.as_posix()), portable(f), compress_type=ZIP_DEFLATED, compresslevel=9
                    )
        for f in ("pilot.zip", "clauses.json"):
            shutil.copyfile(source / f, staging / f)
        validate.validate(staging)
        (out / "facts").mkdir(exist_ok=True, parents=True)
        for f in [
            root / "resources.json",
            root / "contrast.html",
            root / "incident.html",
            *facts.iterdir(),
        ]:
            shutil.copyfile(f, out / f.relative_to(root))
        shutil.copyfile(staging / "controls.zip", out / "controls.zip")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results", type=Path, default=ROOT / "results")
    a = p.parse_args()
    pack(a.results, a.results)
