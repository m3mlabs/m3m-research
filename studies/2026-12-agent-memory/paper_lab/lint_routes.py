"""Replay the 2023 Helm decision before and during the July 2025 review."""

import re
import tempfile
from functools import partial
from pathlib import Path

from field_lab.history import digest, show
from native_lab.world import isolated
from review.citation_frame import PAPER
from review.move_sample import BINARY

from .citation_review import invoke
from .collect import sha
from .competing import materialize
from .endpoint import address, attempt, repair
from .lint_build import MID, OLD, REPO, START, rev
from .move_trial import summary
from .projected import key, material
from .projected_review import Workspace
from .score import lines

CODE = "pkg/lint/rules/template.go"
QUIET = "cmd/helm/testdata/output/lint-quiet-with-"
EARLY = {QUIET + j + ".txt" for j in ("warning", "error")}
NOW = {p.replace("cmd/helm/", "pkg/cmd/") for p in EARLY}
CLI = Path("../release12/target/release/m3m").resolve()
REASON = next(
    s[2:] for s in (PAPER / "helm-placements.md").read_text().splitlines() if s.startswith("> ")
)
CHOICES = dict(
    validation=(CODE, 191, 194), call=(CODE, 52, 54), fixture=(QUIET + "error.txt", 4, 4)
)


def sequence():
    base = rev(START + "^")
    parent = rev(MID + "^")
    last = rev(MID + "^2")
    paths = [CODE, *sorted(EARLY | NOW)]
    changes = show(
        REPO, "rev-list", "--reverse", "--first-parent", f"{OLD}..{base}", "--", *paths
    ).splitlines()
    branch = show(REPO, "rev-list", "--reverse", "--first-parent", f"{base}..{last}").splitlines()
    assert branch[0] == START and len(branch) == 6 and base not in changes
    return (
        [("saved", OLD)]
        + [("history", r) for r in changes]
        + [("base", base)]
        + [("branch", r) for r in branch]
        + [("parent", parent), ("landed", MID)]
    )


def expose(view, i, h):
    view.names.add(CODE)
    status, files, n = material(REPO, h, view.names, view.known)
    assert status == "checked" and set(files) == {CODE}
    parent = rev(h + "^1")
    view.visit(
        dict(
            tree=status,
            head=h,
            parent=parent,
            signature=key(files),
            projected_bytes=n,
            eligible=1,
            present=1,
            pos=i,
        )
    )
    exists = set(
        show(REPO, "ls-tree", "--name-only", "-r", h, "--", *sorted(EARLY | NOW)).splitlines()
    )
    assert exists in [EARLY, NOW]
    materialize(view, h, exists)
    if h == OLD:
        assert not (view.repo / (QUIET + "warning.txt")).read_bytes()
    return dict(objects=dict(view.objects), parent=parent)


def save(view, choice, tier, *, place=None):
    env = isolated(view.repo.parent / (choice + "-" + tier))
    env.update(GIT_ALLOW_PROTOCOL="", GIT_NO_REPLACE_OBJECTS="1", GIT_OPTIONAL_LOCKS="0")
    initial = [place or CHOICES[choice]]
    tried = []
    for spans in [initial, repair(view.repo, initial)]:
        r = attempt(view.repo, env, CLI, spans, REASON)
        tried.append(dict(sites=address(spans), accepted=bool(r)))
        if r:
            break
    assert r and r["tier"] == "proposed"
    uid = r["id"]
    call = partial(invoke, CLI, view.repo, env)
    seen = call("show", uid)
    assert seen["token"] == r["token"] and seen["reason"] == REASON
    if tier == "confirmed":
        live = call("confirm", uid, "--expect", seen["token"])
        assert live["tier"] == tier and live["id"] == uid
    return (call, uid, tier), dict(
        choice=choice, tier=tier, tag=digest(REASON.encode()), tried=tried
    )


def queries(view, h, parent, agg):
    body = (view.repo / CODE).read_text().splitlines()

    def number(match):
        (n,) = [i for i, s in enumerate(body, 1) if match in s]
        return n

    comment = number("Templates directory is optional")
    control = number("validateTemplatesDir(templatesPath)")
    start = number("func validateTemplatesDir(")
    stop = body.index("}", start) + 1
    q = dict(
        file=CODE,
        distant=CODE + ":1",
        control=CODE + ":" + str(control),
        optional=CODE + ":" + str(comment),
        validation=f"{CODE}:{start}-{stop}",
    )
    for path in view.objects:
        if path in EARLY | NOW:
            q["warning" if "warning.txt" in path else "error"] = path
    diffs = {}
    for k, b in [("step", parent), ("aggregate", agg)]:
        if not b:
            continue
        spans = []
        for path in sorted(view.objects):
            data = view.command(
                "diff", "--no-ext-diff", "--no-textconv", "--no-renames", "-U0", b, h, "--", path
            ).decode()
            for n, s in re.findall(r"(?m)^@@ -[0-9,]+ \+([0-9]+)(?:,([0-9]+))? @@", data):
                first, size = int(n), int(s or 1)
                if size:
                    spans.append(f"{path}:{first}-{first + size - 1}")
        diffs[k] = spans
    return q, diffs


def check(state, h, parent, agg, queries):
    call, uid, tier = state

    def validate(r):
        assert r["id"] == uid and r["tier"] == tier and r["reason"] == REASON

    def at(*args):
        rec = call("show", uid, *args)
        validate(rec)
        (s,) = rec["sides"]
        return summary(s)

    def match(recs):
        seen = [z for g in recs for z in g["raises"]]
        for z in seen:
            validate(z)
        assert len(seen) <= 1
        return bool(seen)

    def review(span, base):
        doc = call("review", span, "--max-rows", "all")
        assert doc["selection"]["base"] == base and len(doc["mems"]) <= 1
        if not doc["mems"]:
            return None
        (r,) = doc["mems"]
        validate(r)
        return dict(
            sections=r["sections"], unchanged=r["content_unchanged"], site=summary(r["sides"][0])
        )

    visible = at()
    locked = at("--at", h)
    drift = match(call("drift", "--all", "--max-rows", "all")["groups"])
    answers = [q for q in sorted(queries) if match(call("lookup", q, "--max-rows", "all")["sites"])]
    result = dict(
        visible=visible,
        at=locked,
        drift=drift,
        matches=answers,
        step=review("HEAD^1..HEAD", parent),
    )
    if agg:
        result["aggregate"] = review(rev(MID + "^") + "...HEAD", agg)
    return result


def run():
    rows = []
    with tempfile.TemporaryDirectory(prefix="helm-routes-") as d:
        view = Workspace(Path(d).resolve(), REPO)
        for i, (stage, h) in enumerate(sequence()):
            row = dict(stage=stage, head=h, **expose(view, i, h))
            if not i:
                stores = {}
                row["tried"] = {}
                for choice in CHOICES:
                    for tier in ("proposed", "confirmed"):
                        name = choice + "_" + tier
                        stores[name], row["tried"][name] = save(view, choice, tier)
                print(row["tried"], flush=True)
            agg = show(REPO, "merge-base", h, rev(MID + "^")) if stage == "branch" else None
            row["base"] = agg
            q, diff = queries(view, h, row["parent"], agg)
            row.update(targets=q, hunks=diff)
            look = set(q.values()) | {t for paths in diff.values() for t in paths}
            row["records"] = {
                name: check(state, h, row["parent"], agg, look) for name, state in stores.items()
            }
            rows.append(row)
            print(
                i,
                stage,
                h[:8],
                len(look),
                [int(r["step"] is not None) for r in row["records"].values()],
                flush=True,
            )
    return rows


if __name__ == "__main__":
    assert sha(CLI) == BINARY
    a = run()
    b = run()
    assert a == b
    lines(PAPER / "helm-routes.jsonl", a)
