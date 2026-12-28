"""Score delayed placement on the fixed calendar. No fitting input contains future labels."""

import argparse
import json
import math
from statistics import median

if __package__:
    from .learning_sites import BASELINES, TARGETS, build, owner, rank_menus, test
    from .portfolios import P, emit, encode
    from .prediction import csv_text
    from .site_reach import expected
else:
    from learning_sites import BASELINES, TARGETS, build, owner, rank_menus, test
    from portfolios import P, emit, encode
    from prediction import csv_text
    from site_reach import expected


def bounds(values):
    seq = list(values)
    return dict(min=min(seq), median=median(seq), max=max(seq))


def learn(menus, stream):
    decisions = {m.ident: dict(m.baseline) for m in menus}
    train = {}
    logs = []
    for other in (True, False):
        for kind in TARGETS:
            column = ("other" if other else "any") + "_" + kind
            output = list(rank_menus(menus, stream, kind, other))
            logs.extend(output)
            assert len(output) == len(menus)
            for r in output:
                decisions[r["id"]][column] = r["chosen"]
            train[column] = dict(
                opportunities=sum(v.usable(kind) for v in stream),
                owners=len({v.owner for v in stream if v.usable(kind)}),
                releases=len({v.earlier for v in stream if v.usable(kind)}),
                assignments=len({v.later for v in stream if v.usable(kind)}),
                no_feedback=sum(r["n"] == 0 for r in output),
                multiple_without_feedback=sum(r["n"] == 0 and len(r["values"]) > 1 for r in output),
                **{k: bounds(r[k] for r in output) for k in ("n", "contributors", "jobs")},
                training_releases=bounds(r["releases"] for r in output),
            )
    return decisions, train, logs


def compare(pairs, chosen):
    relevant = [r for r in pairs if r["decision"] == "preserve"]
    search_jobs = {r["id"] for r in relevant if r["search"]}
    search_total = sum(r["search"] for r in relevant)

    def success(r):
        return chosen.get(r["earlier"]) in r["hits"]

    hits = [r for r in pairs if success(r)]
    useful = [r for r in relevant if success(r)]
    changed = [r for r in relevant if 0 < len(r["hits"]) < r["size"]]
    jobs = {r["id"] for r in useful}
    plain_jobs = {r["id"] for r in relevant if r["deployed"]}
    more = [r for r in useful if not r["search"]]
    wins = sum(not r["deployed"] for r in useful)
    losses = sum(r["deployed"] and not success(r) for r in relevant)
    add_wins = sum(not r["deployed"] for r in more)
    add_losses = sum(r["deployed"] and not r["search"] and not success(r) for r in relevant)
    return dict(
        returns=len(hits),
        unrated=sum(not r["reviewed"] for r in hits),
        revise=sum(r["decision"] == "revise" for r in hits),
        relevant=len(relevant),
        preserve=len(useful),
        assignments=len(jobs),
        earlier=len({r["earlier"] for r in useful}),
        wins=wins,
        losses=losses,
        delta=wins - losses,
        gained_jobs=len(jobs - plain_jobs),
        lost_jobs=len(plain_jobs - jobs),
        plus_pairs=len(more),
        plus_jobs=len(jobs - search_jobs),
        union_pairs=search_total + len(more),
        union_jobs=len(jobs | search_jobs),
        extra_wins=add_wins,
        extra_losses=add_losses,
        new_jobs=len(jobs - plain_jobs - search_jobs),
        missed_jobs=len(plain_jobs - jobs - search_jobs),
        sensitive=len(changed),
        sensitive_hits=sum(success(r) for r in changed),
    )


def uniform(pairs):
    keep = [r for r in pairs if r["decision"] == "preserve"]
    search_jobs = {r["id"] for r in keep if r["search"]}
    no_search = [r for r in keep if not r["search"]]
    entirely_new = [r for r in keep if r["id"] not in search_jobs]
    score = expected(keep)
    return dict(
        returns=expected(pairs)["n"],
        unrated=expected([r for r in pairs if not r["reviewed"]])["n"],
        revise=expected([r for r in pairs if r["decision"] == "revise"])["n"],
        preserve=score["n"],
        assignments=score["jobs"],
        earlier=score["releases"],
        plus_pairs=expected(no_search)["n"],
        plus_jobs=expected(entirely_new)["jobs"],
        union_pairs=round(sum(r["search"] for r in keep) + expected(no_search)["n"], 6),
        union_jobs=round(len(search_jobs) + expected(entirely_new)["jobs"], 6),
        wins=expected([r for r in keep if not r["deployed"]])["n"],
        losses=round(
            sum(r["deployed"] for r in keep) - expected([r for r in keep if r["deployed"]])["n"], 6
        ),
    )


def project_splits(pairs, choices):
    per = []
    opportunities = [r for r in pairs if r["decision"] == "preserve"]
    for name in sorted({r["project"] for r in opportunities}):
        group = [r for r in opportunities if r["project"] == name]
        for key in [*choices, "uniform"]:
            if key == "uniform":
                qual = uniform(group)
            else:
                qual = compare(group, choices[key])
            per.append(
                dict(
                    project=name,
                    rule=key,
                    n=len(group),
                    reached=qual["preserve"],
                    additional=qual["plus_pairs"],
                    wins=qual["wins"],
                    losses=qual["losses"],
                    delta=round(qual["wins"] - qual["losses"], 6),
                )
            )
    return per


def project_stats(per, key):
    g = [r for r in per if r["rule"] == key]
    n = sum(r["n"] for r in g)
    total = math.fsum(r["delta"] for r in g)
    return dict(
        projects=len(g),
        better=sum(r["delta"] > 0 for r in g),
        worse=sum(r["delta"] < 0 for r in g),
        equal_pp=round(math.fsum(100 * r["delta"] / r["n"] for r in g) / len(g), 6),
        omitted_pp=bounds(round(100 * (total - r["delta"]) / (n - r["n"]), 6) for r in g),
    )


def refit_checks(menus, stream, pairs):
    # The 1-site menus and pairs with identical potential returns never
    # affect a paired difference. Fill those choices without fitting again.
    cohort = [r for r in pairs if r["decision"] == "preserve"]
    varying = {r["earlier"] for r in cohort if 0 < len(r["hits"]) < r["size"]}
    for target in sorted({owner(r["project"]) for r in pairs}):
        remaining = [r for r in cohort if owner(r["project"]) != target]
        prior = {m.ident: 0 for m in menus if m.owner != target}
        fitted = rank_menus(
            [m for m in menus if m.ident in varying], stream, "preserve", drop=target
        )
        prior.update({v["id"]: v["chosen"] for v in fitted})
        out = compare(remaining, prior)
        yield dict(
            drop=target,
            pairs=out["relevant"],
            hits=out["preserve"],
            gains=out["wins"],
            losses=out["losses"],
            delta=out["delta"],
            change_pp=round(out["delta"] * 100 / out["relevant"], 6),
            extra_wins=out["extra_wins"],
            extra_losses=out["extra_losses"],
        )


def main(write):
    test()
    menus, stream, pairs = build()
    choices, training, logs = learn(menus, stream)
    results = {}
    picks = []
    on_target = {
        r["earlier"]
        for r in pairs
        if r["decision"] == "preserve" and 0 < len(r["hits"]) < r["size"]
    }
    for w in menus:
        picks.append(
            dict(
                id=w.ident,
                project=w.project,
                at=w.at,
                options=len(w.features),
                matters=int(w.ident in on_target),
                **choices[w.ident],
            )
        )
    alternatives = {
        key: {w.ident: choices[w.ident][key] for w in menus} for key in [*BASELINES, *training]
    }
    projects = project_splits(pairs, alternatives)
    for k, selected in alternatives.items():
        counts = compare(pairs, selected)
        changed = {m.ident for m in menus if m.baseline["plain"] != selected[m.ident]}
        counts.update(
            changed=len(changed),
            changed_sensitive=len(changed & on_target),
            project=project_stats(projects, k),
        )
        results[k] = counts
    results["uniform"] = {**uniform(pairs), "project": project_stats(projects, "uniform")}
    plain = results["plain"]
    assert plain["preserve"] == 119 and plain["returns"] == 522
    for k, record in results.items():
        assert (
            abs(record["preserve"] - plain["preserve"] - record["wins"] + record["losses"]) < 3e-6
        )
        if k != "uniform":
            assert (
                record["assignments"] - plain["assignments"]
                == record["gained_jobs"] - record["lost_jobs"]
            )
            assert (
                record["union_jobs"] - plain["union_jobs"]
                == record["new_jobs"] - record["missed_jobs"]
            )
            assert (
                record["plus_pairs"] - plain["plus_pairs"]
                == record["extra_wins"] - record["extra_losses"]
            )
    refits = list(refit_checks(menus, stream, pairs))
    keep = [r for r in pairs if r["decision"] == "preserve"]
    bundle = dict(
        menus=len(menus),
        sensitive=len(on_target),
        training=training,
        policies=results,
        cases=len(keep),
        jobs=len({r["id"] for r in keep}),
        search=sum(r["search"] for r in keep),
        search_jobs=len({r["id"] for r in keep if r["search"]}),
        exclusions={k: bounds(r[k] for r in refits) for k in ("delta", "change_pp")},
    )
    raw = "".join(
        json.dumps(r, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n" for r in logs
    )
    emit(P / "site-training.jsonl", raw, write)
    for name, values in [("fitted", picks), ("groups", projects), ("refits", refits)]:
        emit(P / ("site-" + name + ".csv"), csv_text(values), write)
    emit(P / "site-transfer.json", encode(bundle), write)
    print(len(logs), "fits, scored on", len(pairs), "calendar pairs;", len(refits), "exclusions")
    print("Training", bundle["training"]["other_preserve"])
    for k, v in results.items():
        print(k, v["preserve"], v["assignments"], v["plus_pairs"], v["plus_jobs"], v["returns"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
