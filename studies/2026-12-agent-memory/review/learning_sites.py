"""Fit the frozen location rules with past feedback. Outcomes are retrieval events."""

import hashlib
import math
from collections import Counter, defaultdict
from datetime import datetime
from typing import NamedTuple

if __package__:
    from .portfolios import R, read
    from .prediction import digest, plan
    from .site_choices import conditional, interval, recover, score_checks
    from .site_frame import frame_for
else:
    from portfolios import R, read
    from prediction import digest, plan
    from site_choices import conditional, interval, recover, score_checks
    from site_frame import frame_for

TARGETS = ("all", "preserve", "additional", "paths")
BASELINES = ("first", "widest", "plain", "plain_mean", "prior")


def owner(project):
    return project.split("/")[0].lower()


class Menu(NamedTuple):
    ident: str
    project: str
    owner: str
    at: int
    features: list
    baseline: dict


class Feedback(NamedTuple):
    at: int
    earlier: str
    later: str
    owner: str
    preserve: bool
    search: bool
    x: tuple

    def usable(self, kind):
        return kind == "all" or (self.preserve and (kind != "additional" or not self.search))


def rank(group):
    return [
        (sum(v > u for u in group) - sum(v < u for u in group)) / max(1, len(group) - 1)
        for v in group
    ]


def features(author, history, scores):
    spans = author["spans"]
    n = len(spans)
    files = [s.rsplit(":", 1)[0] for s in spans]
    totals = Counter(files)
    times = defaultdict(list)
    for row in history:
        assert row["project"] == author["project"] and row["available"] < author["available"]
        for path in {s.rsplit(":", 1)[0] for s in row["spans"]}:
            times[path].append(row["available"])
    seen = [len(times[path]) for path in files]
    logits = [None] * n
    probs = [[] for _ in spans]
    for j, row in enumerate(scores):
        assert row["shift"] == j and row["id"] == author["id"]
        for shown, probability in enumerate(conditional(row["plain"], n)):
            site = author["menu"][(j + shown) % n]
            if not j:
                logits[site] = row["plain"]["logits"][shown]
            probs[site].append(probability)
    raw = [
        [-i for i in range(n)],
        [interval(s) for s in spans],
        [-path.count("/") for path in files],
        [totals[path] for path in files],
        seen,
        [max(times[path], default=-1) for path in files],
        logits,
        [math.fsum(p) / n for p in probs],
    ]
    ranked = list(zip(*(rank(row) for row in raw)))
    assert len(ranked) == n and all(len(v) == 8 for v in ranked)
    return ranked, max(range(n), key=seen.__getitem__)


def build():
    authors = plan()[0]
    by_slot = {w["slot"]: w for w in authors.values()}
    events = [r for r in read(R / "replay-stream.jsonl") if r["tree"] == "checked"]
    openings = {r["id"]: r for r in events if r["role"] == "reader"}
    ends = {
        r["id"]: int(datetime.fromisoformat(r["at"]).timestamp())
        for r in events
        if r["role"] == "writer"
    }
    assert len(ends) == len(openings) == 952 and ends.keys() == openings.keys()
    groups = score_checks(authors)
    existing = recover(authors, groups)
    menus = {}
    for k, g in groups.items():
        w = authors[k]
        past = [by_slot[h] for h in openings[k]["prior"]]
        t = int(datetime.fromisoformat(openings[k]["at"]).timestamp())
        assert all(v["available"] < t for v in past) and t <= ends[k] == w["available"]
        values, prior = features(w, past, g)
        fixed = {f: existing[k][f] for f in BASELINES if f != "prior"}
        fixed["prior"] = prior
        assert values[fixed["plain"]][6] == max(v[6] for v in values)
        assert values[fixed["plain_mean"]][7] == max(v[7] for v in values)
        menus[k] = Menu(k, w["project"], owner(w["project"]), ends[k], values, fixed)
    pairs, report = frame_for(existing)
    assert not report["grid_deployed_gaps"] and len(menus) == 867
    stream = []
    for r in pairs:
        hi = r["hits"]
        if not 0 < len(hi) < r["size"]:
            continue
        w = menus[r["earlier"]]
        assert w.at < ends[r["id"]] and w.project == r["project"] == openings[r["id"]]["project"]
        x = contrast(w.features, hi)
        stream.append(
            Feedback(
                ends[r["id"]],
                w.ident,
                r["id"],
                w.owner,
                r["decision"] == "preserve",
                bool(r["search"]),
                x,
            )
        )
    return sorted(menus.values(), key=lambda m: (m.at, m.ident)), sorted(stream), pairs


def contrast(features, hits):
    lo = sorted(set(range(len(features))) - set(hits))
    hi = sorted(hits)

    def term(j):
        x = math.fsum(features[i][j] for i in hi) / len(hi)
        y = math.fsum(features[i][j] for i in lo) / len(lo)
        return (x - y) * 0.5

    return tuple(term(j) for j in range(len(features[0])))


def solve(pool, dim):
    """Ridge normal equations with a fixed penalty and positive pivots."""
    if not pool:
        return [0.0] * dim
    cols = list(zip(*(row.x[:dim] for row in pool)))
    assert len(cols) == dim
    eq = [
        [math.fsum(a * b for a, b in zip(u, v)) + (4 if i == j else 0) for j, v in enumerate(cols)]
        + [math.fsum(u)]
        for i, u in enumerate(cols)
    ]
    for j in range(dim):
        scale = eq[j][j]
        assert scale >= 4 - 1e-9
        eq[j] = [v / scale for v in eq[j]]
        for i in range(dim):
            if i != j:
                amount = eq[i][j]
                eq[i] = [u - amount * v for u, v in zip(eq[i], eq[j])]
    return [row[-1] for row in eq]


def dot(x, w):
    return math.fsum(u * v for u, v in zip(x, w))


def verify_fit(pool, beta):
    """Independently check the optimum of the regularized loss."""
    residual = [dot(row.x, beta) - 1 for row in pool]
    for j, b in enumerate(beta):
        assert abs(math.fsum(r.x[j] * d for r, d in zip(pool, residual)) + 4 * b) < 1e-8


def certificate(pool):
    return hashlib.sha256(
        "".join(f"{v.at} {v.earlier} {v.later}\n" for v in pool).encode()
    ).hexdigest()


def rank_menus(menus, stream, kind, other=True, drop=None):
    dim = 6 if kind == "paths" else 8
    pending = [row for row in stream if row.usable(kind) and row.owner != drop]
    ids = {r.ident for r in sorted(menus, key=lambda m: digest("verify-sites", m.ident))[:24]}
    prior = []
    cache = {}
    for w in menus:
        if w.owner == drop:
            continue
        while len(prior) < len(pending) and pending[len(prior)].at < w.at:
            prior.append(pending[len(prior)])
        banned = w.owner if other else None
        key = (len(prior), banned)
        if key not in cache:
            pool = [row for row in prior if row.owner != banned]
            beta = solve(pool, dim)
            latest = pool[-1].at if pool else None
            assert latest is None or latest < w.at
            report = dict(
                training=certificate(pool),
                n=len(pool),
                contributors=len({r.owner for r in pool}),
                releases=len({r.earlier for r in pool}),
                jobs=len({r.later for r in pool}),
                latest=latest,
            )
            cache[key] = (beta, report)
        beta, report = cache[key]
        if w.ident in ids and drop is None:
            direct = [
                row
                for row in stream
                if row.at < w.at and row.usable(kind) and (not other or w.owner != row.owner)
            ]
            assert certificate(direct) == report["training"]
            verify_fit(direct, beta)
        scores = [round(dot(x, beta), 8) for x in w.features]
        chosen = max(range(len(scores)), key=scores.__getitem__)
        assert 0 <= chosen < len(w.features)
        yield dict(
            id=w.ident,
            owner=w.owner,
            at=w.at,
            scope="other" if other else "any",
            fit=kind,
            **report,
            weights=[round(v, 8) for v in beta],
            values=scores,
            chosen=chosen,
        )


def test():
    assert rank([1, 1, 2]) == [-0.5, -0.5, 1] and rank([1]) == [0]
    one = [(1,) * 8, (-1,) * 8]
    yes = contrast(one, {1})
    assert yes == (-1,) * 8
    rows = [
        Feedback(5, "a", "b", "team", True, False, yes),
        Feedback(6, "a", "c", "team", True, True, yes),
    ]
    readers = [
        Menu("x", "team/x", "team", 5, one, {}),
        Menu("y", "x/y", "x", 6, one, {}),
        Menu("z", "team/z", "team", 7, one, {}),
    ]
    direct = list(rank_menus(readers, rows, "preserve"))
    assert [r["chosen"] for r in direct] == [0, 1, 0]
    assert [r["n"] for r in direct] == [0, 1, 0]
    assert [r["n"] for r in rank_menus(readers, rows, "all", False)] == [0, 1, 2]
    assert [r["n"] for r in rank_menus(readers, rows, "additional", False)] == [0, 1, 1]
    assert all(r["n"] == 0 for r in rank_menus(readers, rows, "paths", False, "team"))
    assert solve(rows[:1], 1) == [-0.2]
