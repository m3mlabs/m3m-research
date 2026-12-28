"""Count decisions surviving authoring, attachment and later delivery, independently."""

import argparse
import datetime
import json
from collections import Counter, defaultdict

if __package__:
    from .portfolios import R, distribution, emit, encode, lag
    from .prediction import P, assess_writers, check, csv_text, digest, plan, read
else:
    from portfolios import R, distribution, emit, encode, lag
    from prediction import P, assess_writers, check, csv_text, digest, plan, read

POLICIES = ("first", "chosen")
ROUTES = ("read", "lookup")


def transport(authors, scores, paths, *, trials=None, texts=None):
    timeline = read(R / "replay-stream.jsonl")
    jobs = {r["id"]: r for r in timeline if r["role"] == "reader" and r["tree"] == "checked"}
    slots = {r["slot"]: k for k, r in authors.items()}
    frozen = {r["project"]: r for r in read(P / "accumulation.jsonl")}
    if trials is None:
        trials = read(P / "forecast-replay.jsonl")
    assert sorted(frozen) == [r["project"] for r in trials] and len(jobs) == 952
    top = json.loads((P / "accumulation-top.json").read_text())
    if texts is None:
        texts = {r["id"]: r for r in read(P / "forecast-text.jsonl")}
    assert set(texts) == {k for k, v in scores.items() if v["status"] == "save"}
    reach = {}
    deposited = {a: set() for a in POLICIES}
    seen = set()
    n = 0
    elapsed = defaultdict(list)
    characters = defaultdict(list)
    probes = Counter()
    for run in trials:
        name = run["project"]
        prev = frozen[name]
        assert [t["slot"] for t in prev["writers"]] == [t["slot"] for t in run["writers"]]
        by_slot = {}
        for w in run["writers"]:
            key = w["id"]
            raw = scores[key]
            expected = authors[key]
            assert slots[w["slot"]] == key
            by_slot[w["slot"]] = w
            for a in POLICIES:
                delivery = w[a]
                if raw["status"] != "save":
                    assert delivery == dict(saved=False)
                    continue
                requested = expected["spans"][int(raw["location"]) if a == "chosen" else 0]
                assert delivery["requested"] == requested
                content = texts[key]
                assert content["hash"] == raw["message"]
                assert delivery["tag"] == content["record_hash"]
                if content["text"]:
                    assert digest(content["text"]) == raw["message"]
                    assert (
                        digest(
                            f"Release {w['slot']} at {expected['commit'][:11]}. " + content["text"]
                        )
                        == delivery["tag"]
                    )
                else:
                    assert content["omitted"]
                if delivery["saved"]:
                    assert delivery["registered"] == delivery.get("retry", [requested])
                    assert len(delivery["registered"]) == 1
                    deposited[a].add(key)
        assert len(run["readers"]) == len(prev["readers"])
        for later, control in zip(run["readers"], prev["readers"]):
            assert all(later[k] == control[k] for k in ("id", "commit", "index", "cells"))
            job = later["id"]
            assert job not in seen
            seen.add(job)
            x = jobs[job]
            assert x["commit"] == later["commit"]
            assert x["prior"] == list(by_slot)[: later["index"]]
            for slot in x["prior"]:
                start = authors[slots[slot]]["available"]
                days = lag(
                    x["at"],
                    datetime.datetime.fromtimestamp(start, datetime.timezone.utc).isoformat(),
                )
                assert days > 0
                elapsed[slots[slot]].append(days)
                n += 1
            for a in POLICIES:
                group = later[a]
                assert len(group["probes"]) == len(later["cells"])
                assert set(group["states"]) == {s for s in x["prior"] if by_slot[s][a]["saved"]}
                for test in group["probes"]:
                    characters[a].append(test["chars"])
                    assert set(test["read"]) <= set(test["mention"])
                    for channel in ("read", "lookup", "opening", "mention"):
                        assert sorted(set(test[channel])) == test[channel]
                        for slot in test[channel]:
                            probes[a + "/" + channel] += 1
                            assert slot in group["states"]
                            k = slots[slot]
                            link = (job, k)
                            if link in paths:
                                assert (k in top[job]) == (int(paths[link]["bm25"]) <= 5)
                            row = reach.setdefault(
                                link,
                                dict(
                                    id=job,
                                    earlier=k,
                                    project=name,
                                    decision=paths.get(link, {}).get("assessment", "outside"),
                                    top=int(k in top[job]),
                                    **{
                                        p + "_" + c: 0
                                        for p in POLICIES
                                        for c in ("read", "lookup", "mention", "opening")
                                    },
                                ),
                            )
                            row[a + "_" + channel] = 1
    assert n == 19398 and len(seen) == 952 and set(elapsed) == set(authors)
    return (
        reach,
        deposited,
        dict(characters={a: distribution(characters[a]) for a in POLICIES}, counts=dict(probes)),
        elapsed,
        jobs,
    )


def size(items):
    return dict(
        pairs=len(items), jobs=len({j for j, k in items}), authors=len({k for j, k in items})
    )


def transmission(ds, ratings, later, scores, deposited, reach):
    for (job, old), fact in sorted(ds.items()):
        key = job, old
        mark = later.get(key, {})
        writer = ratings.get(old, {})
        recorded = scores[old]["status"] == "save"
        assert recorded == bool(mark) == bool(writer)
        stated = mark.get("grade") == "states"
        clean = stated and mark["detail"] == "yes"
        useful = clean and writer["grade"] == "supported"
        row = dict(
            id=job,
            earlier=old,
            project=fact["project"],
            kind=fact["assessment"],
            evidence=fact["support"],
            top=int(int(fact["bm25"]) <= 5),
            status=scores[old]["status"],
            save=int(recorded),
            support=writer.get("grade", ""),
            site=writer.get("detail", ""),
            transfer=mark.get("grade", ""),
            scope=mark.get("scope", ""),
            stated=int(stated),
            point=int(clean),
            strict=int(useful),
            multiple=int(int(scores[old]["count"]) > 1),
        )
        for policy in POLICIES:
            row[policy + "_saved"] = int(old in deposited[policy])
            for route in ROUTES:
                label = policy + "_" + route
                row[label] = reach.get(key, {}).get(label, 0)
                assert row[label] <= row[policy + "_saved"] <= row["save"]
        yield row


def size_of(rows, *conds):
    return size([(x["id"], x["earlier"]) for x in rows if all(x[k] for k in conds)])


def funnel(rows):
    result = dict(
        identified=size_of(rows),
        authored=size_of(rows, "save"),
        stated=size_of(rows, "stated"),
        supported_point=size_of(rows, "point"),
        strict=size_of(rows, "strict"),
        transfer=Counter(r["transfer"] or "absent" for r in rows),
        scope=Counter(r["scope"] or "absent" for r in rows),
    )
    for policy in POLICIES:
        storage = policy + "_saved"
        result[policy] = dict(saved=size_of(rows, storage), usable=size_of(rows, "strict", storage))
        for route in ROUTES:
            col = policy + "_" + route
            result[policy][route] = dict(
                delivered=size_of(rows, col),
                explicit_point=size_of(rows, "stated", col),
                point=size_of(rows, "point", col),
                strict=size_of(rows, "strict", col),
                strict_extra=size_of([r for r in rows if not r["top"]], "strict", col),
                carries=size_of([r for r in rows if r["scope"] == "carry"], col),
                boundary=size_of([r for r in rows if r["scope"] == "boundary"], col),
            )
    return result


def paired(cases, route, jobs, outside):
    first, picked = [
        {r["id"] for r in cases if r["strict"] and r[a + "_" + route]} for a in POLICIES
    ]
    levels = {}
    for label, ids in (("chosen", picked), ("first", first)):
        totals = {
            p: sum(jobs[x]["project"] == p for x in ids)
            for p in sorted({x["project"] for x in jobs.values()})
        }
        sizes = Counter(v["project"] for v in jobs.values())
        drops = [(len(ids) - totals[p]) / (len(jobs) - sizes[p]) for p in totals]
        extras = {j for (j, k), r in outside.items() if r[label + "_" + route]}
        levels[label] = dict(
            n=len(ids),
            fraction=len(ids) / len(jobs),
            lo=min(drops),
            hi=max(drops),
            projects=sum(v > 0 for v in totals.values()),
            if_outside=len(ids | extras),
        )
    return dict(
        **levels, both=len(first & picked), lost=len(first - picked), gain=len(picked - first)
    )


def summarize():
    q, paths, ds, sample = plan()
    scores = assess_writers(q)
    early = check("basis")
    reviews = {r["earlier"]: r for r in early if r["first"] == r["number"]}
    later = {(r["id"], r["earlier"]): r for r in check("match")}
    reach, saved, transport_totals, elapsed, jobs = transport(q, scores, paths)
    cases = list(transmission(ds, reviews, later, scores, saved, reach))
    keep = [r for r in cases if r["kind"] == "preserve"]
    changed = [r for r in cases if r["kind"] == "revise"]
    repeats = [r for r in early if r["first"] != r["number"]]
    markers = {r["earlier"] for r in cases}
    lost = {r["id"] for r in keep if r["status"] == "missing"}
    result = dict(
        authors=len(q),
        pairs=sum(map(len, elapsed.values())),
        jobs=len(jobs),
        status=Counter(r["status"] for r in scores.values()),
        tokens={k: sum(int(x[k] or 0) for x in scores.values()) for k in ("input", "output")},
        stored={p: len(ids) for p, ids in saved.items()},
        pressure=transport_totals,
        sample=dict(
            n=len(sample),
            status=Counter(scores[k]["status"] for k in sample),
            grades=Counter(v["grade"] for k, v in reviews.items() if k in sample),
            locations=Counter(v["detail"] for k, v in reviews.items() if k in sample),
        ),
        repeats=dict(
            n=len(repeats),
            **{
                f: sum(reviews[r["earlier"]][f] == r[f] for r in repeats)
                for f in ("grade", "detail")
            },
        ),
        content_bound=len(lost | {r["id"] for r in keep if r["strict"]}),
        keep=funnel(keep),
        revise=funnel(changed),
        multiple=funnel([r for r in keep if r["multiple"]]),
        placements={},
        returns={},
        future={},
    )
    multi = [r for r in scores.values() if r["status"] == "save" and int(r["count"]) > 1]
    result["choice"] = dict(
        n=len(multi),
        displayed_first=sum(r["choice"] == "0" for r in multi),
        lexical_first=sum(r["location"] == "0" for r in multi),
        chance=sum(1 / int(r["count"]) for r in multi),
        locations_changed=sum(r["location"] != "0" for r in multi),
    )
    outside = {k: r for k, r in reach.items() if k not in paths}
    for route in ROUTES:
        result["placements"][route] = paired(keep, route, jobs, outside)
        for policy in POLICIES:
            key = policy + "_" + route
            seen = [p for p, r in reach.items() if r[key]]
            result["returns"][key] = dict(
                all=size(seen),
                outside=size([p for p in seen if p in outside]),
                types=Counter(reach[p]["decision"] for p in seen),
                multiple=size([p for p in seen if int(scores[p[1]]["count"]) > 1]),
            )
    for status in sorted(result["status"]):
        ids = {k for k, r in scores.items() if r["status"] == status}
        result["future"][status] = dict(
            n=len(ids),
            decision=len(ids & markers),
            exposures=distribution([len(elapsed[k]) for k in ids]),
            days=distribution([max(elapsed[k]) for k in ids]),
        )
    return result, cases, list(reach[k] for k in sorted(reach))


def test():
    cases = [
        dict(id=i, earlier=i, strict=int(i != 4), chosen_read=int(i != 2), first_read=int(i != 1))
        for i in range(5)
    ]
    jobs = {i: dict(project=str(i % 2)) for i in range(5)}
    q = paired(cases, "read", jobs, {})
    assert (q["both"], q["gain"], q["lost"]) == (2, 1, 1) and q["chosen"]["n"] == 3
    print("Placement counts checked")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--check", action="store_true")
    args = p.parse_args()
    test()
    if not args.check:
        out, entries, links = summarize()
        emit(P / "forecast-cases.csv", csv_text(entries), args.write)
        emit(P / "forecast-reach.csv", csv_text(links), args.write)
        emit(P / "forecast-results.json", encode(out), args.write)
        print(out["status"], out["sample"])
        print(out["placements"])
