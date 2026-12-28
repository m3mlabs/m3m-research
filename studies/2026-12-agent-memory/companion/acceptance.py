"""Connect acceptance examples to the observed values on one undisclosed input."""

from collections import Counter

from review.ratify_frame import signature
from review.unit_frame import ARMS, FIELDS, ORDERS, N, check, message, population

ROUTES = {
    "plain": ("plain", "plain"),
    "zero": ("zero", "zero"),
    "mem": ("count", "amount"),
    "index": ("index_count", "index_amount"),
}


def job(q, d, key, samples, observations):
    check(q, d, key)
    field = FIELDS[q["domain"]][q["position"]]
    display = samples[q["id"], "plain"]["display"]
    at = (
        4
        if q["id"] == "z003"
        else next(
            i
            for i, x in enumerate(key["inputs"])
            if x[field["source"]] % q["size"] and key["original"][i] != key["after"][i]
        )
    )
    expected = [key[k][at] for k in ("original", "after")]
    assert expected[0] != expected[1]
    values = {}
    for arm in ARMS:
        s = samples[q["id"], arm]
        v = observations[q["id"], arm]
        assert s["request_hash"] == v["request_hash"] == signature(message(d, arm, display))
        assert s["receipt"] == v["receipt"] and s["response"] == v["response"]
        assert (s["display"], int(s["size"]), s["direction"]) == (
            display,
            q["size"],
            q["direction"],
        )
        wire = None
        if int(s["form"]):
            assert s["unstable"] == "0" and len(v["observations"]) == 72
            wire = v["observations"][at]["wire"]
        passed = [int(s[k]) for k in ("count", "amount")]
        assert sum(passed) <= 1
        if any(passed):
            assert wire == expected[passed.index(1)]
        values[arm] = dict(
            result=s["state"], wire=wire, passed=passed, tokens=[int(s["input"]), int(s["output"])]
        )
    cells = {
        k: str(values[a]["passed"][0]) + str(values[b]["passed"][1]) for k, (a, b) in ROUTES.items()
    }
    assert cells["plain"] != "11" and cells["zero"] != "11"
    return dict(
        id=q["id"],
        domain=q["domain"],
        account=d["account"][0],
        display=display,
        block=q["size"],
        direction=q["direction"],
        field=field["key"],
        source=field["source"],
        probe=at + 1,
        observed=key["inputs"][at],
        target=expected,
        rules=d["expired"],
        examples=d["samples"],
        linked=d["records"],
        outcomes=values,
        cells=cells,
    )


def show(lines, read, contents):
    docs = {q["id"]: q for q in lines("units-packets")}
    tests = {q["id"]: q for q in lines("units-checks")}
    sample = {(s["id"], s["arm"]): s for s in read("units-sessions")}
    observed = {(x["id"], x["arm"]): x for x in lines("units-evidence")}
    assert len(sample) == len(observed) == len(ARMS) * N
    jobs = [job(q, docs[k], tests[k], sample, observed) for k, q in population().items()]
    report = contents("units-results")["summaries"]
    groups = {}
    for name in ("all", *ORDERS):
        subset = [j for j in jobs if name in ("all", j["display"])]
        block = report[name]
        assert len(subset) == block["planned"]
        for k, info in block["joint"].items():
            assert info["available"] == len(subset)
            assert info["cells"] == Counter(j["cells"][k] for j in subset)
        for link, d in block["pairs"].items():
            before, after = link.split("_")
            for w, e in d.items():

                def value(case, key):
                    digits = list(map(int, case["cells"][key]))
                    return sum(digits) / 2 if w == "mean" else digits[int(w == "amount")]

                diffs = Counter(str(float(value(j, after) - value(j, before))) for j in subset)
                assert e["estimate"]["differences"] == diffs
        groups[name] = dict(joint=block["joint"], pairs=block["pairs"])
    return dict(jobs=jobs, groups=groups, routes=ROUTES)
