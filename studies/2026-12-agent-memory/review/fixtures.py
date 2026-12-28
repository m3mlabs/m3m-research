"""Operator export. Embed two inspectable, outcome-independent trials and inert instructions."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

from paper_lab.collect import fingerprint
from paper_lab.design import ROOT, plan
from paper_lab.handoff import incoming
from paper_lab.history import archive, background, briefing, reasons, signoff, sources
from paper_lab.workspace import PLUGIN, materials

# Shared build fingerprints also cover unrelated files being developed concurrently.
# Check only the code, policy tables, runtime instructions and executable relevant to A.
REQUIRED = [
    *[
        "paper_lab/" + s + ".py"
        for s in ["budget", "collect", "design", "history", "judge", "policies", "workspace"]
    ],
    *["native_lab/" + s + ".py" for s in ["clients", "evidence", "tap", "world"]],
    "paper/schedule.json",
    "plugin/context.md",
    "plugin/SKILL.md",
    "plugin/m3m",
]
INSTRUCTIONS = [
    "context.md",
    "skills/m3m/SKILL.md",
    "skills/m3m/references/git.md",
    ".claude-plugin/plugin.json",
    "LICENSE",
]


def emit(path, obj):
    blob = (
        json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, allow_nan=False)
        + "\n"
    )
    if path.exists() and path.read_text() != blob:
        raise RuntimeError("Changed export at " + str(path))
    path.write_text(blob)
    print(path.name, len(blob.encode()))


def files():
    out = {}
    for name in INSTRUCTIONS:
        content = (PLUGIN / name).read_bytes()
        out[name] = dict(
            bytes=len(content), sha256=hashlib.sha256(content).hexdigest(), text=content.decode()
        )
    return out


def fixture(c, receipts):
    first, second, third = sources(c)
    docs = archive(c)
    request, hits, ranks = briefing(c, docs)
    seal = materials(c, docs, request)
    for p in receipts.glob(c["id"] + "/*/try*/request.json"):
        q = json.loads(p.read_text())
        assert q["seal"] == seal and q["prompt"] == request and q["hits"] == hits
    return dict(
        id=c["id"],
        archive=docs,
        steps=[first, second, third],
        background=background(c),
        release_prompt=request,
        release_top3=hits,
        release_ranks=ranks,
        seal=seal,
        november_prompt=incoming(c) if c["lapse"] else None,
        approvals=[
            dict(
                order=j,
                version=v,
                path=p,
                body=b,
                available=p in docs,
                link="delivery/contract.py:" + str(4 + j),
                text=reasons(c, v)[j],
            )
            for j in range(6)
            for v in (0, 1)
            for p, b, *_ in [signoff(c, j, v)]
        ],
    )


def main(args):
    seals = {c["id"]: c["digest"] for c in json.loads((ROOT / "paper/controls.json").read_text())}
    p = json.loads((args.real / "preflight.json").read_text())
    assert p["weights"] == json.loads((ROOT / "checkpoint.json").read_text())["sha"]
    schedule = plan()
    sample = [
        fixture(next(c for c in schedule if c["lapse"] == flag), args.runs)
        for flag in (False, True)
    ]
    emit(ROOT / "paper/example-task.json", sample)
    expected = fingerprint()
    need = {k: expected[k] for k in REQUIRED}
    assert need["plugin/m3m"] == "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
    assert (
        need["plugin/context.md"]
        == "075b3a1a17d97caa73cca58dd99e440cff35f14869b5bbf72b3e48fe58a970ec"
    )
    assert (
        need["plugin/SKILL.md"]
        == "d52e4697a69554ffb5c8ba6e12c27a378773dcfe9ecb1ee1ec2024905c3a4746"
    )
    emit(
        ROOT / "paper/stimulus.json",
        dict(
            files=files(),
            control_sha256=need,
            m3m="0.1.2",
            revision="936837bca5d8fd777d70e27ebbf4fd8cfefc68ef",
            local_model=p["weights"],
            local_first_token_tv=p["tv"],
        ),
    )
    counts = Counter()
    heads = {}
    for path in sorted(args.runs.glob("*/*/try*/complete.json")):
        record = json.loads(path.with_name("request.json").read_text())
        assert record["seal"] == seals[record["id"]]
        assert record["head"] == heads.setdefault(record["id"], record["head"])
        assert all(record["build"][k] == v for k, v in need.items())
        counts[(record["id"], record["arm"])] += 1
    print(
        len(counts), "complete assignments with matching code and seals in", len(heads), "histories"
    )
    if not args.partial:
        assert counts == Counter((c["id"], arm) for c in schedule for arm in c["arms"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--runs", type=Path, default=Path("../runs"))
    parser.add_argument("--real", type=Path, default=Path("../real"))
    parser.add_argument("--partial", action="store_true")
    main(parser.parse_args())
