"""Expose individual decisions, with their assessed scope, independent of retrieval."""

from itertools import product

WHERE = ("chosen", "first")
METHOD = ("issue", "edit")
ROUTE = ("lookup", "read", "full")
METRICS = (
    "supported",
    "stated",
    "point",
    "strict",
    "specific",
    "enrolled",
    "saved",
    "multiple",
    "incremental",
    "deeper",
)


def pair(r):
    return r["id"], r["earlier"]


def detail(r):
    return {k: r[k] for k in ("reason", "refs", "grade", "detail", "scope")} if r else None


def registry(read, lines):
    plans = {r["id"]: r for r in lines("forecast")}
    qwen = {r["id"]: r for r in read("forecast-writers")}
    replies = {r["id"]: r for r in lines("author-replies")}
    texts = {r["id"]: r["text"] for r in lines("author-text")}
    marked = {r["earlier"]: r for r in read("author-basis") if r["first"] == r["number"]}
    recorded = {r["id"]: r for g in lines("author-replay") for r in g["writers"]}
    assert len(plans) == len(qwen) == len(replies) == len(recorded) == 898
    result = {}
    for k, v in replies.items():
        if k not in marked:
            continue
        record = recorded[k]
        sites = {}
        for side in WHERE:
            w = record[side]
            target = v["location"] if side == "chosen" else 0
            assert w["requested"] == plans[k]["spans"][target]
            sites[side] = [w["requested"], w.get("registered", [""])[0]]
        result[k] = dict(
            sites=sites,
            n=v["count"],
            choice=v["choice"] + 1,
            text=texts[k],
            basis=detail(marked[k]),
        )
    return qwen, result


def region(r):
    return [r["path"], r["start"], r["end"]]


def evidence(read, lines):
    claims = {pair(r): r for r in read("author-lines")}
    locations = {pair(r): r for r in lines("distance-citations") + lines("author-citations")}
    probes = {pair(r): r for r in lines("local-replies")}
    jobs = {
        "issue": {e["id"]: e for e in lines("issue-locations")},
        "edit": {e["id"]: e for g in lines("accumulation") for e in g["readers"]},
    }
    volume = {r["id"]: r for r in read("author-volume")}
    assert (len(claims), len(locations), len(probes), len(volume)) == (520, 409, 604, 952)
    out = {}
    for p, r in claims.items():
        k = p[0]
        ref = locations.get(p)
        assert bool(ref) == (r["support"] == "code")
        cites = [[c["path"], c["line"]] for c in ref["citations"]] if ref else []
        assert len(cites) == int(r["cited"])
        commit = jobs["issue"][k]["commit"]
        items = dict(base=commit, source=r["support"], cites=cites)
        for mode, ledger in jobs.items():
            cells = [region(c) for c in ledger[k]["cells"]]
            assert ledger[k]["commit"] == commit
            shown = sum(any(path == f and a <= n <= b for f, a, b in cells) for path, n in cites)
            assert shown == int(r[mode + "_visible"] or 0)
            items[mode] = dict(windows=cells, visible=shown)
        v = volume[k]
        items["traffic"] = {ch: [int(v[ch + "_notes"]), int(v[ch + "_words"])] for ch in ROUTE}
        items["search"] = [int(v["log_" + a]) for a in ("5", "50")]
        ob = probes.get(p)
        if ob:
            assert ob["saved"] and len(ob["probes"]) <= 1
            c = dict(state=ob["state"], drift=ob["drift"])
            if ob["probes"]:
                t = ob["probes"][0]
                for name, window in (("alone", "cell"), ("far", "comparison")):
                    c[name] = [region(t[window]), *[t[name][k] for k in ROUTE]]
                for ch in ROUTE:
                    assert t["alone"][ch] == int(r["issue_" + ch])
            items["isolated"] = c
        out[p] = items
    return out


def items(read, lines):
    qwen, writers = registry(read, lines)
    traces = evidence(read, lines)
    marked = {pair(r): r for r in read("author-match")}
    again = {pair(r): r for r in read("author-again")}
    refs = {pair(r): r for r in read("inventory") if r["calendar"] == "1"}
    for r in read("author-cases"):
        p = pair(r)
        x = refs[p]
        author = writers.get(p[1])
        assert bool(author) == (p in marked) == bool(int(r["saved"]))
        assert x["assessment"] == r["evidence"]
        assert x["checkout"] == traces[p]["base"]
        person = qwen[p[1]]["status"]
        info = {k: int(r[k]) for k in METRICS}
        for side in WHERE:
            for mode, route in product(METHOD, ROUTE):
                k = "_".join((side, mode, route))
                info[k] = int(r[k])
            info[side] = [int(r[side + "_" + col]) for col in ("saved", "resolved", "drift")]
        assert not info["strict"] or info["point"] and info["supported"]
        for field in ("pr", "earlier_pr", "issue", "earlier_issue"):
            assert x[field].startswith("https://github.com/")
        yield dict(
            **{
                k: x[k]
                for k in (
                    "project",
                    "earlier",
                    "pr",
                    "earlier_pr",
                    "issue",
                    "earlier_issue",
                    "interpretation",
                    "id",
                )
            },
            **info,
            days=int(r["days"]),
            trace=traces[p],
            task=r["evidence"],
            qwen=person,
            rank=int(r["depth"] or 0),
            status=r["status"],
            author=author,
            match=detail(marked.get(p)),
            again=detail(again.get(p)),
        )


def packets(lines, table):
    texts = {r["id"]: r["text"] for r in lines("author-text")}
    offered = {r["id"] for r in table}
    jobs = {}
    for g in lines("author-replay"):
        names = {w["slot"]: w["id"] for w in g["writers"]}
        for z in g["readers"]:
            if z["id"] not in offered:
                continue
            cases = jobs[z["id"]] = {}
            for side, mode, ch in product(WHERE, METHOD, ROUTE):
                cases["_".join((side, mode, ch))] = sorted(
                    {names[tag] for hit in z[side][mode] for tag in hit[ch]}
                )
    assert set(jobs) == offered
    for r in table:
        for method, ids in jobs[r["id"]].items():
            assert all(i in texts for i in ids)
            assert bool(r[method]) == (r["earlier"] in ids)
            if method.startswith("chosen_issue_"):
                ch = method.split("_")[-1]
                assert len(ids) == r["trace"]["traffic"][ch][0]
    return dict(texts=texts, jobs=jobs)


def show(read, lines, contents):
    table = list(items(read, lines))
    report = contents("author-results")
    assert len(table) == 520 and len(set(map(pair, table))) == 520
    for action, group in product(("preserve", "revise"), ("all", "several")):
        scope = report["condition"][action + "_" + group]
        cohort = [r for r in table if r["task"] == action and (group == "all" or r["multiple"])]
        assert len(cohort) == scope["stages"]["identified"]["pairs"]
        for side, mode, route in product(WHERE, METHOD, ROUTE):
            path = side + "_" + mode + "_" + route
            rows = [r for r in cohort if r[path] and r["strict"]]
            count = scope[mode + "_" + route][side]["strict"]
            assert len(rows) == count["pairs"]
            assert len({x["id"] for x in rows}) == count["jobs"]
            assert len({x["earlier"] for x in rows}) == count["authors"]
            if action == "preserve" and group == "all":
                assert report["return_bounds"][path]["known"] == count["jobs"]
    budget = [r for r in read("author-budget") if r["match"] == "project"]
    routes = read("author-routes")
    assert len(budget) == 12 and len(routes) == 54
    return dict(
        cases=table,
        packets=packets(lines, table),
        author=report["author"],
        reach=report["return_bounds"],
        budgets=budget,
        routes=routes,
    )
