"""Open all contrasting repeat repairs, checking against the study ledger."""

import argparse
import difflib
from collections import defaultdict
from pathlib import Path

from .adjudicate import identifier
from .effects import DEST, data
from .packets import tag
from .repair import parse
from .score import get, lines
from .selector_evidence import original, private


def losses(pre, post):
    if post.get("error"):
        return dict(error=post["error"])
    before, after = pre["outcomes"], post["outcomes"]
    lost = {q for q, v in before.items() if v == "passed" and after.get(q) != "passed"}
    failed = {q for q, v in after.items() if v == "failed"}
    assert lost or failed
    return dict(lost=sorted(lost), failed=sorted(failed))


def review(parent, show=None, full=False):
    folder = parent / "real"
    pairs = defaultdict(dict)
    edits = {}
    for r in data("replication-repairs"):
        edits[r["id"], int(r["copy"]), r["arm"]] = r
    for r in data("replication-pairs"):
        if int(r["delta"]):
            pairs[r["id"]][int(r["copy"])] = int(r["delta"])
    assert len(edits) == 642 and len(pairs) == 19
    info = {r["id"]: r for r in data("opportunity")}
    tests = defaultdict(list)
    for r in data("public-controls"):
        tests[r["id"]].append(r)
    out = []
    for n, (k, group) in enumerate(sorted(pairs.items()), 1):
        if show and n not in show:
            continue
        opening = get(folder / "packets" / (k + ".json"))
        ok = next(r for r in tests[k] if r["status"] == "reproduced")
        pre = next(original(folder, k, [ok]))["before"]
        seen = {}
        if show:
            print(n, k, info[k]["point"], info[k]["conveys"], info[k]["reason"], info[k]["comment"])
            if full:
                print(opening["payload"][:700])
        for i, sign in sorted(group.items()):
            text = {}
            record = dict(id=k, round=i + 1)
            for arm in ("archive", "summary"):
                r = edits[k, i, arm]
                visible = get(folder / "replication" / f"{k}.{i}.{arm}.json")["visible"]
                assert tag(visible) == r["response"]
                patch = identifier(parse(visible, opening["allowed"]))
                assert patch == r["patch"]
                trials, _ = private(parent, "replication", k, r)
                won = (sign == 1) == (arm == "summary")
                assert won == bool(int(r["resolved"])) == bool(int(r["second"]))
                if not won:
                    record.update(arm=arm, tests=[losses(pre, after) for after in trials])
                text[arm] = visible
            out.append(record)
            if show:
                t = record["tests"][0]
                print(
                    i + 1,
                    "loser",
                    record["arm"],
                    "issues",
                    t.get("error") or sorted({x.split("::")[-1] for x in t["failed"] + t["lost"]}),
                )
                if full:
                    for arm, body in text.items():
                        print(arm, seen.get(body, body))
                        seen[body] = f"Same as {arm} in round {i + 1}."
                else:
                    a, b = (v.splitlines() for v in text.values())
                    print("\n".join(difflib.unified_diff(a, b, "base", "note", n=1, lineterm="")))
    if not show:
        assert len(out) == 33
        lines(DEST / "repeat-failures.jsonl", out)
        print(len(pairs), "assignments", len(out), "discordant pairs verified")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--show", type=int, nargs="+")
    p.add_argument("--full", action="store_true")
    args = p.parse_args()
    review(args.root.resolve(), args.show, args.full)
