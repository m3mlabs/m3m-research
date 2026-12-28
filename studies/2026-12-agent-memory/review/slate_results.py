"""Paired ranking estimates on the full roster, conditional on recall and by period."""

import argparse
import json
from collections import Counter, defaultdict
from statistics import fmean, median

if __package__:
    from .slate_checks import table, validate
    from .slate_design import ARMS
    from .slate_rank import conditional, order_of
    from .slate_support import KINDS, ratings
    from .statement_gaps import jobs
    from .threads import check
    from .verify import flip, infer, records
else:
    from slate_checks import table, validate
    from slate_design import ARMS
    from slate_rank import conditional, order_of
    from slate_support import KINDS, ratings
    from statement_gaps import jobs
    from threads import check
    from verify import flip, infer, records


PAIRS = (("excerpt", "note"), ("source", "both"))
PERIODS = ("past", "recent")
METHODS = ("git", *ARMS)


def selections(s, runs):
    menu = [p["head"] for p in s["candidates"]]
    target = s["older"]
    k = s["id"]
    d = dict(git=s["original"] if target in menu else 0)
    if not d["git"]:
        assert not any((k, a + "0") in runs for a in ARMS)
        d.update(dict.fromkeys(ARMS, 0))
        return d
    assert menu.index(target) + 1 == d["git"]
    for arm in ARMS:
        a, b = [runs[k, arm + c] for c in "01"]
        ranks, score = order_of(menu, a, b)
        first = order_of(menu, a)[0]
        last = order_of(menu, b)[0]
        d[arm] = ranks.index(target) + 1
        for j, (r, ordered) in enumerate(zip([a, b], [first, last])):
            d[arm + "_rank" + str(j)] = ordered.index(target) + 1
            d[arm + "_top" + str(j)] = ordered[0]
            d[arm + "_mass" + str(j)] = round(conditional(r["result"])[0], 9)
            d[arm + "_in" + str(j)] = r["meta"]["tokens"]
        d[arm + "_selection"] = ranks[0]
        d[arm + "_target"] = round(score[target], 9)
        d[arm + "_tie"] = int(list(score.values()).count(max(score.values())) > 1)
    return d


def cases(log, labels):
    material = {r["head"]: r for r in records("slate-material")}
    for s, p in jobs():
        target = s["older"]
        k = s["id"]
        row = dict(
            period=s["period"],
            batch=p["batch"],
            index=p["index"],
            project=p["project"],
            id=k,
            older=target,
            grade=p["grade"],
            days=s["days"],
            pos=s["query"]["pos"],
            shared=s["shared"],
            origin_code=p["origin_code"],
            fate=p["fate_code"],
            original=s["original"],
            partial=s["limited"],
            shortened=s["shortened"],
            source_short=s["source_short"],
            disordered=s["disordered"],
            **selections(s, log),
        )
        if row["git"]:
            r = log[k, "source0"]
            d = r["marker"]
            row.update(
                seq=r["meta"]["seq"],
                identifier=int(bool(d["numbers"] or d["prefix"])),
                query_cut=int(material[k]["pieces"]["query"]["truncated"]),
                message_cut=int(material[target]["pieces"]["message"]["truncated"]),
                patch_cut=int(material[target]["pieces"]["patch"]["truncated"]),
                target_position=r["meta"]["order"].index(target) + 1,
            )
            if row["origin_code"] in "RG":
                for kind in KINDS:
                    v = labels[target, kind]
                    row["mark_" + kind] = v["mark"]
                    row["distort_" + kind] = v["distortion"]
                    row["opposed_" + kind] = v["opposed"]
        yield row


def summary(rows, k):
    pos = [r[k] for r in rows]
    o = dict(
        top=sum(v == 1 for v in pos),
        two=sum(v in (1, 2) for v in pos),
        mrr=round(fmean(1 / v if v else 0 for v in pos), 8),
        positions=dict(Counter(map(str, pos))),
    )
    if k in ARMS:
        x = [r for r in rows if r["git"]]
        o.update(
            flip=sum(r[k + "_top0"] != r[k + "_top1"] for r in x),
            flipped_hit=sum((r[k + "_rank0"] == 1) != (r[k + "_rank1"] == 1) for r in x),
            top0=sum(r[k + "_rank0"] == 1 for r in x),
            top1=sum(r[k + "_rank1"] == 1 for r in x),
            from_git=sum(r["git"] != 1 and r[k] == 1 for r in x),
            lose_git=sum(r["git"] == 1 and r[k] != 1 for r in x),
            tied=sum(r[k + "_tie"] for r in x),
        )
        for j in "01":
            o["tokens" + j] = sum(r[k + "_in" + j] for r in x)
        mass = [r[k + "_mass" + j] for r in x for j in "01"]
        if mass:
            o.update(
                probability_min=min(mass),
                probability_mean=round(fmean(mass), 7),
                probability_median=median(mass),
                low_mass=sum(m < 0.5 for m in mass),
            )
    return o


def contrast(rows, x, y, alpha, groups=False):
    def score(r, k, order=""):
        return int(r[k] == 1) if not order else int(r.get(k + "_rank" + order) == 1)

    d = [score(r, y) - score(r, x) for r in rows]
    n = len(d)
    assert n >= 2
    out = infer(d, alpha)
    # Python 3.9 and 3.12 use slightly different variance algorithms.
    for field in ("lower", "upper"):
        out[field] = round(out[field], 10)
    assert out["lost"] + out["gained"] + out["tied"] == n
    out.update(
        before=sum(score(r, x) for r in rows),
        after=sum(score(r, y) for r in rows),
        n_missing=0,
        best=sum(d),
        worst=sum(d),
        net0=sum(score(r, y, "0") - score(r, x, "0") for r in rows),
        net1=sum(score(r, y, "1") - score(r, x, "1") for r in rows),
        changed=sum(r.get(y + "_selection") != r.get(x + "_selection") for r in rows),
    )
    if groups:
        totals = defaultdict(list)
        for v, r in zip(d, rows):
            totals[r["project"]].append(v)
        net = [sum(a) for a in totals.values()]
        subsets = [(sum(d) - sum(a)) / (len(d) - len(a)) for a in totals.values()]
        out.update(
            positive=sum(t > 0 for t in net),
            negative=sum(t < 0 for t in net),
            tie=net.count(0),
            grouped_tail=flip(net),
            equal=fmean(fmean(a) for a in totals.values()),
            omit_min=min(subsets),
            omit_max=max(subsets),
            contributions={k: [len(a), a.count(1), a.count(-1)] for k, a in totals.items()},
        )
    return out


def describe(rows, alpha=0.05, groups=False):
    if not rows:
        return dict(n=0)
    result = dict(
        n=len(rows),
        reached=sum(bool(r["git"]) for r in rows),
        projects=len({r["project"] for r in rows}),
        sources=len({r["older"] for r in rows}),
        methods={k: summary(rows, k) for k in METHODS},
    )
    if len(rows) > 1:
        result.update({y: contrast(rows, x, y, alpha, groups) for x, y in PAIRS})
    return result


def subsets(rows, period):
    landed = [r for r in rows if r["git"]]
    out = dict(
        frame=describe(rows, 0.025 if period == "past" else 0.05, True),
        landed=describe(landed, 0.05, True),
        other=describe([r for r in rows if r["project"] != "django/django"]),
    )
    first = {}
    for r in sorted(rows, key=lambda r: r["pos"]):
        first.setdefault((r["project"], r["older"]), r)
    out["once"] = describe(list(first.values()))
    for name, keep in [
        ("initial", lambda r: r["batch"] == "citation"),
        ("reserve", lambda r: r["batch"] == "reserve"),
        ("visited", lambda r: r["fate"] in "SQ"),
        ("sustained", lambda r: r["fate"] == "S"),
        ("qualified", lambda r: r["fate"] == "Q"),
        ("reason", lambda r: r["origin_code"] == "R"),
        ("goal", lambda r: r["origin_code"] == "G"),
        ("repair", lambda r: r["grade"][0] == "F"),
        ("revision", lambda r: r["grade"][0] == "C"),
        ("precedent", lambda r: r["grade"][0] == "K"),
        ("separate", lambda r: not r["shared"]),
        ("overlap", lambda r: r["shared"]),
        ("under90", lambda r: r["days"] < 90),
        ("quarter", lambda r: 90 <= r["days"] < 365),
        ("year", lambda r: r["days"] >= 365),
        ("identifier", lambda r: r.get("identifier", 0)),
        ("hidden", lambda r: not r.get("identifier", 0)),
        ("ordered", lambda r: not r["disordered"]),
        (
            "unclipped",
            lambda r: r["git"] and not any(r[k] for k in ("message_cut", "patch_cut", "query_cut")),
        ),
    ]:
        out[name] = describe([r for r in rows if keep(r)])
    out["flags"] = {
        k: sum(bool(r.get(k)) for r in landed)
        for k in (
            "identifier",
            "query_cut",
            "message_cut",
            "patch_cut",
            "partial",
            "shortened",
            "source_short",
            "disordered",
        )
    }
    return out


def costs(writers, readers, repeated):
    occurrence = Counter(v for j in records("slate-orders") for v in j["order"])
    assert len(occurrence) == len(writers) and sum(occurrence.values()) == 3030
    clips = {
        r["head"]: r["pieces"]["excerpt"]
        for r in records("slate-material")
        if r["head"] in occurrence
    }
    return dict(
        writers=len(writers),
        readers=len(readers),
        appearances=sum(occurrence.values()),
        write_input=sum(r["input"] for r in writers),
        write_output=sum(r["output"] for r in writers),
        one_use_input=sum(occurrence[v["id"]] * v["input"] for v in writers),
        one_use_output=sum(occurrence[v["id"]] * v["output"] for v in writers),
        token_cap=sum(v["finish"] == "token_cap" for v in writers),
        clipped=sum(v["clipped"] for v in writers),
        empty=sum(not v["visible"] for v in writers),
        visible=sum(v["visible"] for v in writers),
        over50=sum(v["words"] > 50 for v in writers),
        excerpt_clipped=sum(v["truncated"] for v in clips.values()),
        excerpt_tokens=sum(v["tokens"] for v in clips.values()),
        repeated_sources=sum(n > 1 for n in occurrence.values()),
        maximum_reuse=max(occurrence.values()),
        histogram=dict(Counter(map(str, occurrence.values()))),
        repeat_input=sum(r["input"] for r in readers if r["copy"] == "repeat"),
        total_read=sum(r["input"] for r in readers),
        identical=sum(r["same"] for r in repeated),
        same_top=sum(r["first"] for r in repeated),
        max_gap=round(max(r["maximum"] for r in repeated), 9),
    )


def run(write):
    logs, writers, readers, repeated = validate()
    labels = ratings()[2]
    all_cases = list(cases(logs, labels))
    assert len(all_cases) == 986 and sum(bool(r["git"]) for r in all_cases) == 606
    assert len(labels) == len(
        {(r["older"], k) for r in all_cases if "mark_note" in r for k in KINDS}
    )
    table("slate-choices", all_cases, write)
    out = {p: subsets([r for r in all_cases if r["period"] == p], p) for p in PERIODS}
    out["costs"] = costs(writers, readers, repeated)
    assert out["costs"]["total_read"] == out["costs"]["repeat_input"] + sum(
        out[p]["frame"]["methods"][k]["tokens" + i] for k in ARMS for i in "01" for p in PERIODS
    )
    check("slate-results.json", json.dumps(out, sort_keys=True, indent=2) + "\n", write)
    for p in PERIODS:
        d = out[p]["frame"]
        print(p, d["n"], d["reached"], {k: d["methods"][k]["top"] for k in METHODS})
        for a, b in PAIRS:
            t = d[b]
            print(
                b,
                {
                    k: round(t[k], 5)
                    for k in (
                        "mean",
                        "lower",
                        "upper",
                        "gained",
                        "lost",
                        "sign_flip",
                        "grouped_tail",
                    )
                },
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
