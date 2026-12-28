"""Compute order-averaged candidate ranks from observed next-digit probabilities."""

import math


def conditional(result):
    raw = result["p"]
    logits = result["logits"]
    assert len(logits) == len(raw) == 5
    assert all(math.isfinite(v) and v >= 0 for v in raw)
    positive = [math.exp(v - max(logits)) for v in logits]
    mass = math.fsum(raw)
    assert 0 < mass <= 1.00001
    values = [v / mass for v in raw]
    for a, b in zip(values, positive):
        assert abs(a - b / math.fsum(positive)) < 0.00001
    return mass, values


def order_of(choices, a, b=None):
    first = dict(zip(a["meta"]["order"], conditional(a["result"])[1]))
    assert first.keys() == set(choices) and len(choices) == 5
    if b is not None:
        assert a["meta"]["order"] == b["meta"]["order"][::-1]
        second = dict(zip(b["meta"]["order"], conditional(b["result"])[1]))
        first = {k: (x + second[k]) * 0.5 for k, x in first.items()}
    # Python sorts stably. The base sequence here must be Git's original order.
    return sorted(choices, key=lambda k: -first[k]), first


def check_ranks():
    def mk(order, weight):
        p = [w / 100 for w in weight]
        return dict(meta=dict(order=list(order)), result=dict(p=p, logits=[math.log(w) for w in p]))

    base = list("abcde")
    a = mk("ecbda", [3, 14, 2, 2, 3])
    b = mk("adbce", [10, 8, 52, 9, 8])
    assert order_of(base, a)[0] == list("caebd")
    assert order_of(base, b)[0] == list("bacde")
    ranks, scores = order_of(base, a, b)
    assert ranks == list("cbaed")
    assert abs(scores["c"] - (14 / 24 + 9 / 87) / 2) < 1e-12
    assert order_of(base, b, a)[0] == ranks
    tie = mk("edcba", [1] * 5)
    assert order_of(base, tie)[0] == base


if __name__ == "__main__":
    check_ranks()
    print("Verified forced choice, different digit masses, reversal and tie breaking")
