"""Cross-check the strict answers on a second chart and exchanged historical tests."""

import re

if __package__:
    from .helm_lint import charts
    from .verify import records
else:
    from helm_lint import charts
    from verify import records


def examine():
    v = charts()
    (search,) = records("helm-search")
    prior = search["commits"][7]["head"]
    assert prior == search["commits"][8]["parents"][0]
    assert prior.startswith("b6e3301be")
    pairs = [(i, i) for i in range(17)]
    cross = [(0, 1), (2, 3), (4, 5), (16, 12)]
    for a, b in cross:
        pairs.extend([(a, b), (b, a)])
    runs = records("helm-action")
    assert [(d["i"], d["j"], d["rep"]) for d in runs] == [
        (i, j, k) for i, j in pairs for k in (1, 2)
    ]
    own = {r["i"]: r["build"] for r in runs if r["i"] == r["j"]}
    assert own[14]["original"] == own[15]["original"]
    assert all(own[a]["original"] != own[b]["original"] for a, b in cross)
    for a, b in zip(runs[::2], runs[1::2]):
        i, j = a["i"], a["j"]
        assert all(a[k] == b[k] for k in a if k not in ("rep", "receipt"))
        g = a["build"]
        assert g["fixture"] == "d3458f6a22ca50b2e680a9b6eb3e7dc409eb7450"
        assert g["original"] == own[i]["original"] and g["test"] == own[j]["original"]
        assert g["head"] == (v[i]["head"] if i < 16 else prior)
        assert g["manifest"] == (v[i]["run"] if i < 16 else own[i]["manifest"])
        for mark in (g["manifest"], g["binary"], a["receipt"], b["receipt"], a["masked"]):
            assert re.fullmatch("[0-9a-f]{64}", mark)
        assert a["name"] == "TestLint_ChartWith" + ("NoTemplatesDir" if j in (5, 8) else "Warnings")
        assert a["ordinary"]
        assert a["strict"] == (i == j and i not in (6, 7, 8, 15))
    return len(pairs)


if __name__ == "__main__":
    print(
        examine(),
        "action test pairs on the same fixture. All eight crossed strict expectations failed.",
    )
