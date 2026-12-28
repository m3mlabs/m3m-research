"""Follow the five successful rollbacks with a second intervention in the sign path."""

from collections import defaultdict

from after_frame import EMPTY, OBSERVED, SHA, constant, index
from verify import records, rows


def analyze():
    transitions = index(records("sequence"), lambda x: x["head"])
    history = index(records("after-frame"), lambda x: x["id"])
    cases = [r for r in rows("after-pairs") if r["undo"] == "pass"]
    changes = [r for r in rows("after-pairs") if r["number"] == "17" and r["undo"] == "fail"]
    assert len(cases) == 5 and {q["number"] for q in cases} == {"17"}
    assert len(changes) == 7
    old = history[cases[0]["earlier"]]
    commit = constant("alternate_route.py", "CHANGE")
    parent = transitions[commit]["parent"]
    assert max(history[x["id"]]["start"] for x in changes) < transitions[commit]["step"]
    assert transitions[commit]["step"] < min(history[x["id"]]["start"] for x in cases)
    original = {r["id"]: r["variant"] for r in records("after-inputs") if r["panel"] == "reference"}
    heads = {"parent": (parent, EMPTY), "child": (commit, EMPTY)}
    heads.update({r["id"]: (r["base"], original[r["id"]]) for r in cases})
    checks = index(records("alternate-route"), lambda x: (x["label"], x["bypass"], x["rollback"]))
    n = 0
    for label, (head, control) in heads.items():
        assert 17 in transitions[head]["active"]
        assert transitions[head]["environment"] == old["environment"]
        group = defaultdict(list)
        sources = set()
        for bypass in range(1 + int(label != "parent")):
            variants = set()
            for rollback in (0, 1):
                v = checks.pop((label, bypass, rollback))
                assert v["head"] == head and v["probe"] == old["probe"]
                assert v["forward"] == old["forward"] and v["control"] == control
                assert (v["variant"] != control) == bool(bypass)
                assert all(SHA.fullmatch(v[t]) for t in ("source", "variant"))
                assert (not v["edited"] and not bypass) or (
                    bypass and SHA.fullmatch(v["edited"]) and v["source"] != v["edited"]
                )
                sources.add(v["source"])
                variants.add((v["variant"], v["edited"]))
                trial = v["results"]
                assert len(trial) == 2 and set(trial) <= OBSERVED
                group[bypass].append(trial[0] if trial[0] == trial[1] else "disagree")
                n += 2
            assert len(variants) == 1
        assert len(sources) == 1
        print(label, dict(group))
    assert n == 52 and not checks


if __name__ == "__main__":
    analyze()
