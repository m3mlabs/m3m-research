"""Keep both dated approvals and one decisive input together for offline review."""

from collections import Counter

from review.ratify_frame import signature
from review.supersession_frame import ARMS, N, message, population, validate_dates


def show(lines, read, contents):
    cases = population()
    documents = {d["id"]: d for d in lines("supersession-packets")}
    keys = {d["id"]: d for d in lines("supersession-checks")}
    info = {(d["id"], d["arm"]): d for d in read("supersession-sessions")}
    measured = {(d["id"], d["arm"]): d for d in lines("supersession-evidence")}
    scaled = {(d["id"], d["arm"]): d for d in read("supersession-wire")}
    diagnosis = {(d["id"], d["arm"]): d for d in read("supersession-mistakes")}
    summary = contents("supersession-results")["summaries"]
    assert len(info) == len(measured) == len(scaled) == len(diagnosis) == N * len(ARMS)
    jobs = []
    for k, q in cases.items():
        d = documents[k]
        validate_dates(q, d)
        key = keys[k]
        field = key["amended"]
        vec = key["original"]
        after = key["after"]
        # Pick the first input that distinguishes the two contracts, before
        # considering any model's estimated effect or its observed answer.
        j = next(i for i, a in enumerate(vec) if a[field] != after[i][field])
        order = info[k, ARMS[0]]["display"]
        results = {}
        for arm in ARMS:
            r = info[k, arm]
            e = measured[k, arm]
            digest = signature(message(d, arm, order))
            assert r["display"] == order and r["unstable"] == "0"
            assert r["request_hash"] == e["request_hash"] == digest == key["packets"][arm]
            assert r["receipt"] == e["receipt"] and r["response"] == e["response"]
            typed = int(r["form"])
            wire = None
            if typed:
                wire = e["observations"][j]["wire"]
                assert len(e["observations"]) == 72
                original = arm.startswith("sep_")
                if int(r["resolved"]):
                    assert wire == (vec if original else after)[j]
                if int(r["stale"]):
                    assert wire == (after if original else vec)[j]
            v = scaled[k, arm]
            diag = diagnosis[k, arm]
            assert v["strict"] == r["resolved"] == diag["correct"] and diag["typed"] == r["form"]
            assert diag["revised_key"] == field and v["probes"] == "72"
            multiplier = int(v["size"]) if v["alternative"] == "1" else 0
            bad = {}
            if typed:
                for label in ("revised", "stable"):
                    name = diag[label + "_key"]
                    reference = vec if original else after
                    count = sum(
                        s["wire"][name] != t[name] for s, t in zip(e["observations"], reference)
                    )
                    assert count == int(diag[label + "_errors"])
                    if count:
                        bad[name] = count
                        if multiplier:
                            assert diag[label + "_family"] == "block"
                            assert all(
                                s["wire"][name] == multiplier * t[name]
                                for s, t in zip(e["observations"], reference)
                            )
                assert bool(bad) == bool(int(r["wrong"]))
            results[arm] = dict(
                state=r["state"], wire=wire, output=int(r["output"]), size=multiplier, bad=bad
            )
        jobs.append(
            dict(
                id=k,
                name=d["account"][0],
                domain=d["domain"],
                display=order,
                record=d["confirmed"],
                update=d["repair"],
                approved="\n".join(d["outside"]).strip(),
                field=field,
                probe=j + 1,
                sample=key["inputs"][j],
                october=vec[j],
                november=after[j],
                results=results,
            )
        )
    panels = {}
    for group in ["all", "summary_first", "document_first"]:
        group_jobs = [d for d in jobs if group in ("all", d["display"])]
        stats = summary[group]
        for arm in ARMS:
            counts = Counter(d["results"][arm]["state"] for d in group_jobs)
            assert counts == stats["arms"][arm]["states"]
        for contrast in stats["changes"].values():
            if contrast["field"] not in ("resolved", "stale"):
                continue
            hit = "right" if contrast["field"] == "resolved" else "earlier"
            cells = Counter(
                "".join(
                    str(int(d["results"][contrast[x]]["state"] == hit)) for x in ("base", "test")
                )
                for d in group_jobs
            )
            assert cells == contrast["cells"]
        panels[group] = dict(arms=stats["arms"], changes=stats["changes"])
    return dict(jobs=jobs, panels=panels)
