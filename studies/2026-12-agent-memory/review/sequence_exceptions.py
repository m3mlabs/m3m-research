"""Reconstruct the two post hoc diagnostics on all historical transitions."""

import re
from collections import Counter

from decisions import calibration, constant, digest
from sequence_frame import verify
from sequence_results import follow
from verify import records


def probe(text, health=False):
    mark = "except BaseException as e:\n"
    detail = constant("sequence_exceptions.py", "DETAIL")
    if health:
        extra = constant("sequence_exceptions.py", "EXTRA")
        detail = detail.replace("    print(", extra + "    print(")
    assert text.count(mark) == 1
    return digest(text.replace(mark, mark + detail))


def pair(trials, sha, health=False):
    a, b = trials
    assert a == b and a["probe"] == sha
    d = a["detail"]
    name = a["status"]
    if name in ("pass", "fail"):
        assert d is None
    else:
        assert re.fullmatch("[A-Za-z_][A-Za-z0-9_]{0,70}", d["name"])
        flags = {"health", "recursion", "circular", "argument", "large"}
        if health:
            flags.update({"filtered", "slow"})
        assert set(d) == flags | {"name"} and all(isinstance(d[k], bool) for k in flags)
        assert name == {
            "ModuleNotFoundError": "ImportError",
            "FailedHealthCheck": "other",
        }.get(d["name"], d["name"])
    return name, d


def exceptions(events, text):
    observations = iter(records("sequence-exceptions"))
    kinds = Counter()
    for r in events:
        code = r["code"]
        for rev, key in [("parent", "prior"), ("head", "first")]:
            v = next(observations)
            assert (v["event"], v["code"], v["revision"]) == (r["head"], code, r[rev])
            assert v["program"] == digest(text[code])
            name, d = pair(v["results"], probe(text[code]))
            assert r[key] == v["original"] == name
            if d:
                kinds[d["name"]] += 1
            else:
                kinds[name] += 1
    assert next(observations, None) is None
    print("Sides of each boundary, two trials each", kinds)


def self_reference(states, base, text, pairs, outcomes):
    setting = constant("sequence_health.py", "SETTINGS")
    assert setting == "suppress_health_check=[HealthCheck.too_slow, HealthCheck.filter_too_much]"
    other = text.replace(
        "from hypothesis import settings", "from hypothesis import HealthCheck, settings"
    ).replace("deadline=None)", "deadline=None, " + setting + ")")
    assert other.count(setting) == 1
    a, b = probe(text, True), probe(other, True)
    bad = [i for i, t in enumerate(states) if outcomes[t["head"], 69]["first"] != "pass"]
    assert bad == list(range(bad[0], bad[-1] + 1)) and len(bad) == 79
    panel = [dict(head=base["base"], environment=base["environment"]), states[0]]
    panel.extend(states[bad[0] - 1 : bad[-1] + 2])
    observations = records("sequence-health")
    assert len(panel) == len(observations) == 83
    counts = Counter()
    for i, (s, r) in enumerate(zip(panel, observations)):
        assert s["head"] == r["revision"] and s["environment"] == r["environment"]
        assert re.fullmatch("[a-f0-9]{64}", r["test"])
        assert r["present"] == bool(i) and r["same_setting"] == (i >= 2)
        name, detail = pair(r["original"], a, True)
        result, _ = pair(r["exempt"], b, True)
        expected = outcomes[s["head"], 69]["first"] if i else pairs[69, "base"]["trial1"]
        assert name == expected
        counts[name, result] += 1
        if name == "other":
            assert detail["name"] == "FailedHealthCheck" and detail["health"]
            assert detail["filtered"] and not detail["slow"]
    print("Self-reference, two trials per setting", counts)


if __name__ == "__main__":
    _, pairs, text = calibration()
    _, targets, series, queues, outcomes = verify("all")
    events = [
        r
        for r in follow(series, targets, queues, outcomes)
        if r["event"] in ("departure", "recovery", "other_nonpass")
    ]
    assert len(events) == 12
    exceptions(events, text)
    self_reference(series[69], targets[69], text[69], pairs, outcomes)
