"""Run before inference. Assert schedule, leakage and outcome controls."""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .design import ROOT, manifest, plan
from .history import FIELDS, TARGET, archive, briefing, signoff, sources, versions
from .judge import control, grade
from .workspace import materials


def verify(c):
    docs = archive(c)
    prompt, hits, ranks = briefing(c, docs)
    hidden = {i for i, v in enumerate(c["levels"]) if v == "handover" and c["lapse"]}
    for i in range(6):
        for v in range(2):
            path, body, ref, _ = signoff(c, i, v)
            if i in hidden:
                assert path not in docs and ref not in prompt
            else:
                assert docs[path] == body and FIELDS[c["domain"]][i].rules[versions(c)[v][i]] in body
    initial = materials(c, docs, prompt)
    if hidden:
        other = dict(c, bits=[1 - v if i in hidden else v for i, v in enumerate(c["bits"])])
        otherdocs = archive(other)
        assert otherdocs == docs
        assert materials(other, otherdocs, briefing(other, otherdocs)[0]) == initial
    assert len(ranks) == 6 - len(hidden)
    before, after = versions(c)
    empty = grade(c, {TARGET: sources(c)[0][TARGET]})
    assert not any(empty["correct"]) and not empty["resolved"]
    for bits in [before, after, [0] * 6, [1] * 6, [1 - b for b in after]]:
        s = grade(c, control(c, bits))
        assert s["policy"] == bits and s["resolved"] == (bits == after)
        assert s["correct"] == [int(b == a) for b, a in zip(bits, after, strict=True)]
        assert s["initial"] == [int(b == a) for b, a in zip(bits, before, strict=True)]
    return dict(
        id=c["id"],
        items=len(docs),
        bytes=sum(len(s.encode()) for s in docs.values()),
        digest=initial,
        masked=len(hidden),
        ranks=ranks,
        hits=hits,
        controls=6,
    )


def main():
    assert json.loads((ROOT / "paper/schedule.json").read_text()) == manifest()
    cases = plan()
    assert len(cases) == len({c["id"] for c in cases}) == 192
    assert sum(len(c["arms"]) for c in cases) == 480
    with ThreadPoolExecutor(4) as pool:
        output = list(pool.map(verify, cases))
    assert sum(r["masked"] for r in output) == 128
    assert len({r["digest"] for r in output}) == 192
    path = Path("paper/controls.json")
    text = json.dumps(output, sort_keys=True, separators=(",", ":")) + "\n"
    if path.exists():
        assert path.read_text() == text
    else:
        path.write_text(text)
    print(
        len(output),
        "histories,",
        sum(r["controls"] for r in output),
        "controls,",
        sum(r["masked"] > 0 for r in output),
        "leak tests",
    )


if __name__ == "__main__":
    main()
