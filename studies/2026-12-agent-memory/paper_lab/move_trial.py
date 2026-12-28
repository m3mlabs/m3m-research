"""Mount a checked pair of historical transitions and vary just confirmation."""

import tempfile
from functools import partial
from pathlib import Path

from field_lab.history import digest, git
from native_lab.world import isolated
from review.move_sample import TEXT

from .accumulation import check_blob
from .citation_review import WAIT, invoke
from .endpoint import attempt
from .handoff import copy_store
from .moves import records
from .sequence import checkout


def summary(side):
    return {k: side[k] for k in ("resolution", "path", "found", "drifted", "start", "end")}


def drift(call, uid):
    d = call("drift", "--all", "--max-rows", "all")
    alerts = [a for g in d["groups"] for a in g["raises"]]
    if not alerts:
        return None
    (item,) = alerts
    assert item["id"] == uid and item["tier"] == "confirmed"
    (side,) = item["sides"]
    return summary(side)


def prior(call, uid, dst, n):
    response = call("lookup", f"{dst}:{n}")
    messages = [m for g in response["sites"] for m in g["raises"]]
    assert all(m["id"] == uid for m in messages)
    return dict(lookup=bool(messages), before=drift(call, uid))


def follow(call, uid, parent):
    result = call("review", "HEAD^1..HEAD", "--max-rows", "all")
    assert result["selection"]["base"] == parent
    listed = result["mems"]
    row = None
    if listed:
        (entry,) = listed
        assert (
            entry["id"] == uid and entry["sections"] == ["raises"] and entry["tier"] == "confirmed"
        )
        (side,) = entry["sides"]
        row = dict(unchanged=entry["content_unchanged"], resolution=side["resolution"])
    return dict(review=row, after=drift(call, uid))


def content(repo, mirror, revision, path, oid):
    f = repo / path
    assert f.is_file() and f.resolve() == f
    work = f.read_bytes()
    expect = git(mirror, "show", revision + ":" + path)
    if work == expect:
        return None
    try:
        return check_blob(work, digest(expect), oid)
    except AssertionError:
        return dict(unmatched=digest(work), object_id=oid)


def basis(v):
    return digest(v.encode())


def selection(repo, side, path, line):
    if side["resolution"] not in ("resolved", "moved"):
        return "unresolved"
    if (side["found"] or side["path"]) != path:
        return "elsewhere"
    if not side["start"] <= line <= side["end"]:
        return "outside"
    text = (repo / path).read_bytes().decode().split("\n")
    observed = "\n".join(text[side["start"] - 1 : side["end"]])
    if observed != side["basis"] or side["drifted"]:
        return "changed"
    return "confirm"


def replay(temp, mirror, r, cli):
    repo, g = checkout(temp, mirror, dict(head=r["base"], tree="checked"))
    src, dst = r["source"], r["destination"]
    first, n = r["site"]["start"], r["site"]["at"]
    original = isolated(temp / "leave")
    active = isolated(temp / "act")
    text = TEXT.format(base=r["base"])
    row = dict(uid=r["uid"], expansion={}, message=basis(text))

    def visit(stage, path, oid):
        rev = r[stage]
        if stage != "base":
            g("checkout", "-qB", "main", rev)
        assert g("rev-parse", "HEAD").strip() == rev
        if oid == "0" * 40:
            assert not (repo / path).is_file()
            return True
        extra = content(repo, mirror, rev, path, oid)
        if extra:
            row["expansion"][stage] = extra
            if "unmatched" in extra:
                return False
        if stage != "later":
            selected = records((repo / path).read_bytes())[(first if stage == "base" else n) - 1]
            if digest(selected) != r["site"]["digest"]:
                return False
        return True

    def unavailable():
        return dict(row, status="converted")

    if not visit("base", src, r["old"]):
        return unavailable()
    old = partial(invoke, cli, repo, original)
    new = partial(invoke, cli, repo, active)
    item = attempt(repo, original, cli, [(src, first, first)], text, timeout=WAIT)
    if not item:
        return dict(row, status="refused")
    uid = item["id"]
    assert item["tier"] == "proposed"
    response = old("confirm", uid, "--expect", item["token"])
    assert response["tier"] == "confirmed"
    shown = old("show", uid)
    assert shown["reason"] == text and shown["tier"] == "confirmed"
    (start,) = shown["sides"]
    row.update(
        registered=summary(start),
        saved=basis(start["basis"]),
        adjustment=bool(item.get("adjusted")),
    )
    copy_store(Path(original["M3M_STORE"]), Path(active["M3M_STORE"]))
    if not visit("move", dst, r["current"]):
        return unavailable()
    row["alert"] = drift(old, uid)
    current = new("show", uid)
    (spot,) = current["sides"]
    assert current["reason"] == text and basis(spot["basis"]) == row["saved"]
    row["spot"] = summary(spot)
    row["action"] = selection(repo, spot, dst, n)
    if row["action"] == "confirm":
        done = new("confirm", uid, "--expect", current["token"])
        assert done["tier"] == "confirmed"
        fresh = new("show", uid)
        (updated,) = fresh["sides"]
        assert fresh["reason"] == text and basis(updated["basis"]) == row["saved"]
        row["checked"] = summary(updated)
    if not visit("parent", dst, r["current"]):
        return unavailable()
    modes = {"leave": old, "act": new}
    for key, call in modes.items():
        row[key] = prior(call, uid, dst, n)
    if not visit("later", dst, r["latest"]):
        return unavailable()
    for key, call in modes.items():
        row[key].update(follow(call, uid, r["parent"]))
    if row["action"] != "confirm":
        assert row["leave"] == row["act"]
    return dict(row, status="done")


def trial(mirror, r, source, cli):
    assert source["uid"] == r["uid"]
    if source["trees"] != ["checked"] * 4:
        return dict(uid=r["uid"], status="safety")
    with tempfile.TemporaryDirectory(prefix="moved-marker-") as td:
        return replay(Path(td).resolve(), mirror, r, cli)
