"""Retain a record, confirm an unchanged move or attach to the strict assertion."""

import tempfile
from functools import partial
from pathlib import Path

from field_lab.history import digest, show
from native_lab.world import isolated
from replay_lab.validate import safety
from review.citation_frame import PAPER
from review.move_sample import BINARY
from review.verify import records

from .citation_review import invoke
from .collect import sha
from .competing import materialize
from .handoff import copy_store
from .lint_build import OLD, REPO
from .lint_routes import CLI, CODE, EARLY, NOW, REASON, check, expose, queries, save
from .move_trial import selection, summary
from .projected_review import Workspace
from .score import lines

ACTION = "pkg/action/lint_test.go"


def register(view):
    old, source = save(view, "fixture", "confirmed")
    call, uid, tier = old
    env = isolated(view.repo.parent / "fixed")
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    copy_store(Path(call.args[2]["M3M_STORE"]), Path(env["M3M_STORE"]))
    fixed = (partial(invoke, CLI, view.repo, env), uid, tier)
    test, entry = save(view, "assertion", "confirmed", place=(ACTION, 156, 157))
    return dict(leave=old, act=fixed, assertion=test), dict(fixture=source, assertion=entry)


def acknowledge(view, state, dest):
    call, uid, _ = state
    before = call("show", uid)
    assert before["reason"] == REASON
    (s,) = before["sides"]
    assert s["resolution"] == "moved"
    outcome = selection(view.repo, s, dest, 4)
    record = dict(before=summary(s), basis=digest(s["basis"].encode()), action=outcome)
    if outcome == "confirm":
        response = call("confirm", uid, "--expect", before["token"])
        assert response["tier"] == "confirmed"
        after = call("show", uid)
        assert after["reason"] == REASON
        (site,) = after["sides"]
        assert s["basis"] == site["basis"]
        record["after"] = summary(site)
    return record


def visit(view, i, r):
    h = r["head"]
    original = expose(view, i, h)
    assert original["parent"] == r["parent"] and original["objects"] == r["objects"]
    (stamp,) = materialize(view, h, {ACTION})
    full, diff = queries(view, h, r["parent"], r["base"])
    assert full == r["targets"]
    body = (view.repo / ACTION).read_text().splitlines()
    (k,) = [n for n, t in enumerate(body, 1) if "testLint.Strict = true" in t]
    assert "testLint.Run(" in body[k] and "result.Errors" in body[k]
    full.update(
        action=ACTION,
        top=ACTION + ":1",
        strict=ACTION + ":" + str(k + 1),
        fixture=full["error"] + ":4",
    )
    return dict(head=h, extra=stamp, targets=full, hunks=diff)


def run(rows):
    out = []
    with tempfile.TemporaryDirectory(prefix="helm-confirm-") as folder:
        view = Workspace(Path(folder).resolve(), REPO)
        for i, r in enumerate(rows):
            item = visit(view, i, r)
            if not i:
                stores, item["tried"] = register(view)
            elif i == 9:
                assert r["head"].startswith("726b2f6f0")
                item["move"] = acknowledge(view, stores["act"], r["targets"]["error"])
            targets = set(item["targets"].values()) | {
                n for spans in item["hunks"].values() for n in spans
            }
            data = {
                k: check(x, r["head"], r["parent"], r["base"], targets) for k, x in stores.items()
            }
            if i < 9:
                assert data["leave"] == data["act"]
            orig = set(r["targets"].values()) | {n for spans in r["hunks"].values() for n in spans}
            same = dict(data["leave"], matches=[n for n in data["leave"]["matches"] if n in orig])
            assert same == r["records"]["fixture_confirmed"]
            item["records"] = data
            print(
                i,
                r["stage"],
                "drift",
                [int(x["drift"]) for x in data.values()],
                "review",
                [int(bool(x["step"])) for x in data.values()],
                flush=True,
            )
            out.append(item)
    return out


if __name__ == "__main__":
    rows = records("helm-routes")
    assert sha(CLI) == BINARY and len(rows) == 23
    assert all(safety(REPO, r["head"]) == "unsafe_link" for r in rows)
    locations = [ACTION, CODE, *sorted(EARLY | NOW)]
    changes = show(
        REPO,
        "rev-list",
        "--first-parent",
        "--reverse",
        OLD + ".." + rows[14]["head"],
        "--",
        *locations,
    )
    assert changes.splitlines() == [r["head"] for r in rows[1:14]]
    first = run(rows)
    assert first == run(rows)
    lines(PAPER / "helm-confirm.jsonl", first)
