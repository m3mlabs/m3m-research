"""Record lookup, review and full drift at the Kiota policy transitions."""

import argparse
import json
import tempfile
from functools import partial
from pathlib import Path

from field_lab.history import git
from native_lab.world import isolated
from replay_lab.validate import safety
from review.citation_frame import PAPER
from review.kiota import FILTER, MOVE, POINTS, REVERSE, START, source_trace
from review.move_sample import BINARY

from .citation_review import invoke
from .collect import sha, write
from .handoff import copy_store
from .kiota import MIRROR
from .move_trial import summary
from .sequence import advance, checkout

POLICY = {
    "replace": "Kiota plugin output replaces responses with one string 2XX to limit size. The orchestrator does not consume the original responses. Recheck if this assumption changes. See #4672 and #4748.",
    "preserve": "Keep plugin response details. Consumers need more than plain text. Check descriptions and revisit the old single-response comment. See #4945 and #5118.",
    "filter": "Plugin generation filters error responses. Check the successful responses and the outdated single-response comment. See #5842.",
}
PLACES = {k: [k] for k in POINTS}
PLACES["joint"] = list(POINTS)


def same(call, m, selections, prev, rule, recover):
    info = dict(changed=False, attempt=selections, refusal="same", writes=0)
    if not recover:
        return prev, info
    pts = [
        f"{v['found'] or v['path']}:{v['start']}"
        for v in m["sides"]
        if v["resolution"] in ("resolved", "moved") and v["start"] == v["end"]
    ]
    if sorted(pts) != sorted(selections):
        return prev, dict(info, action="mismatch")
    current = m
    if prev[1] != rule:
        call("update", m["id"], "--expect", m["token"], "--reason", POLICY[rule])
        current = call("show", m["id"])
        assert current["reason"] == POLICY[rule]
        info.update(action="update", writes=1)
    elif any(x["drifted"] or x["resolution"] == "moved" for x in m["sides"]):
        info.update(action="confirm")
    else:
        return prev, dict(info, action="clean")
    if current["tier"] == "proposed" or info["action"] == "confirm":
        call("confirm", m["id"], "--expect", current["token"])
        info["writes"] += 1
    final = call("show", m["id"])
    assert final["reason"] == POLICY[rule] and final["tier"] == "confirmed"
    return (m["id"], rule), dict(
        info, changed=True, adjustments=0, recorded=[summary(v) for v in final["sides"]]
    )


def take(call, which, row, prev, recover=False):
    selections = [f"{x}:{y}" for x, y in (row["loc"][k] for k in PLACES[which])]
    rule = row["truth"]
    options = []
    if prev:
        m = call("show", prev[0])
        assert m["reason"] == POLICY[prev[1]] and m["tier"] == "confirmed"
        options = ["--replaces", m["id"], "--expect", m["token"]]
    try:
        link = call("link", *selections, *options, "--reason", POLICY[rule])
    except RuntimeError as err:
        if "Error: selection " in str(err):
            return prev, dict(changed=False, attempt=selections, refusal="selection", writes=0)
        if (
            prev
            and "already holds these same endpoints" in str(err)
            and "nothing was written" in str(err)
        ):
            return same(call, m, selections, prev, rule, recover)
        raise
    assert link["tier"] == "proposed"
    uid = link["id"]
    assert not prev or uid != prev[0]
    assert call("confirm", uid, "--expect", link["token"])["tier"] == "confirmed"
    saved = call("show", uid)
    assert saved["reason"] == POLICY[rule] and saved["tier"] == "confirmed"
    return (uid, rule), dict(
        changed=True,
        writes=2,
        action="replace" if prev else "create",
        attempt=selections,
        adjustments=len(link["adjusted"]),
        recorded=[summary(v) for v in saved["sides"]],
    )


def show_result(call, row, prev, review=False):
    uid, rule = prev
    results = {}
    for k, (path, n) in row["loc"].items():
        groups = call("lookup", f"{path}:{n}", "--max-rows", "all")["sites"]
        items = [v for g in groups for v in g["raises"]]
        assert all(v["id"] == uid and v["reason"] == POLICY[rule] for v in items)
        results[k] = len(items)
    d = call("drift", "--all", "--max-rows", "all")
    items = [v for g in d["groups"] for v in g["raises"]]
    assert all(v["id"] == uid and v["reason"] == POLICY[rule] for v in items)
    m = call("show", uid)
    assert m["reason"] == POLICY[rule] and m["tier"] == "confirmed"
    out = dict(
        lookup=results,
        rule=rule,
        pending=bool(items),
        current=rule == row["truth"],
        sites=[summary(a) for a in m["sides"]],
    )
    if review:
        e = call("review", "HEAD^1..HEAD", "--max-rows", "all")
        assert e["selection"]["base"] == row["parent"]
        out["review"] = None
        if e["mems"]:
            (v,) = e["mems"]
            assert v["id"] == uid and v["reason"] == POLICY[rule] and v["sections"] == ["raises"]
            out["review"] = dict(
                unchanged=v["content_unchanged"], states=[side["resolution"] for side in v["sides"]]
            )
    return out


def play(root, cli, rows):
    repo, g = checkout(root, MIRROR, rows[START])
    active = {}
    data = []
    for i, r in rows.items():
        if i != START:
            advance(g, r)
        assert g("rev-parse", "HEAD").strip() == r["head"]
        for path, n in r["loc"].values():
            f = repo / path
            assert f.resolve() == f
            assert f.read_bytes() == git(MIRROR, "show", r["head"] + ":" + path)
            assert n <= len(f.read_bytes().splitlines())
        for place in PLACES:
            if i == START:
                env = isolated(root / (place + "leave"))
                new = isolated(root / (place + "act"))
                follow = isolated(root / (place + "follow"))
                call = partial(invoke, cli, repo, env)
                prev, result = take(call, place, r, None)
                init = dict(index=i, place=place, start=result)
                if prev:
                    init["view"] = show_result(call, r, prev)
                    copy_store(Path(env["M3M_STORE"]), Path(new["M3M_STORE"]))
                    copy_store(Path(env["M3M_STORE"]), Path(follow["M3M_STORE"]))
                    active[place, "leave"] = call, prev
                    active[place, "act"] = partial(invoke, cli, repo, new), prev
                    active[place, "follow"] = partial(invoke, cli, repo, follow), prev
                data.append(init)
            else:
                for arm in ["leave", "act", "follow"]:
                    if (place, arm) not in active:
                        continue
                    call, prev = active[place, arm]
                    edit = i in (MOVE, REVERSE, FILTER)
                    row = dict(index=i, place=place, arm=arm, view=show_result(call, r, prev, edit))
                    if edit and arm != "leave":
                        prev, row["action"] = take(call, place, r, prev, arm == "follow")
                        active[place, arm] = call, prev
                        row["after"] = show_result(call, r, prev)
                    data.append(row)
        print(i, "complete", len(data), flush=True)
        assert not g("status", "--porcelain", "--untracked-files=no")
    return data


def run(cli, repeat):
    assert sha(cli) == BINARY
    rows = source_trace()
    for r in rows.values():
        r["tree"] = safety(MIRROR, r["head"])
        assert r["tree"] == "checked"
    with tempfile.TemporaryDirectory(prefix="kiota-replay-") as td:
        data = play(Path(td).resolve(), cli, rows)
    output = dict(binary=BINARY, sites=rows, policy=POLICY, stages=data)
    if repeat:
        assert json.loads((PAPER / "kiota-review.json").read_bytes()) == json.loads(
            json.dumps(output)
        )
    else:
        write(PAPER / "kiota-review.json", output)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--repeat", action="store_true")
    a = p.parse_args()
    run(a.cli.resolve(), a.repeat)
