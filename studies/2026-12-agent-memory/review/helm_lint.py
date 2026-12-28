"""Check the crossed Helm chart probes and historical test overlays without executing Go."""

import re
from collections import Counter

if __package__:
    from .citation_frame import histories
    from .verify import records
else:
    from citation_frame import histories
    from verify import records

BRANCH = "ca769df36 b703d5b4b eea2d4577 35434947a 1002ec5ae".split()
HEADS = "02ef594a4 b12139a6e 1f3e4ad12 08909e030 430dbf06a d17e603d4".split()
RULES = ("pkg/chart/v2/lint/rules", "internal/chart/v3/lint/rules")
FIX = "0ddbd8b07b55c2a9120ca2a5a343eead71cc8e37"
CHANGES = {6: 3, 7: 4, 8: 5}
SCHEMA = "TestMissingTemplatesDirValidatesSubchartSchema"
MESSAGE = "TestMissingTemplatesDir"
FILE = "TestTemplatesPathIsNotADirectory"
OLD_TEST = "TestBadCrdFile"
EARLY = "TestMissingTemplatesDirIsInfo"
HEX = "[a-f0-9]"


def check_builds(v):
    ids = HEADS + [HEADS[i] for i in CHANGES.values()] + BRANCH + ["a5552edf9", "ad2848b15"]
    kinds = ["published"] * 6 + ["info", "info", "warning"] + ["branch"] * 5 + ["base", "proposal"]
    assert list(v) == list(range(16))
    for i, b in v.items():
        assert b["head"].startswith(ids[i]) and b["variant"] == kinds[i]
        assert b["version"] == "go version go1.27.5 darwin/arm64"
        assert b["toolchain"] == "fc3e42ad253316ca380b8c79650e5949a2070035240bcba14020400eef19d2b0"
        for k in ("head", "module", "sums", "binary", "run", "source"):
            assert re.fullmatch(HEX * (40 if k in ("head", "module", "sums") else 64), b[k])
        changed = ["pkg/lint/rules"] if i == 6 else sorted(RULES) if i in CHANGES else []
        assert b["modified"] == [s + "/template.go" for s in changed]
        assert (b["run"] != b["source"]) == bool(changed)
        if changed:
            for k in ("source", "head", "module", "sums", "count"):
                assert v[CHANGES[i]][k] == b[k]
    assert len({b["binary"] for b in v.values()}) == 15
    assert v[12]["binary"] == v[13]["binary"]
    events = next(t["events"] for t in histories() if t["project"] == "helm/helm")
    ix = {e[0]: i for i, e in enumerate(events)}

    def pos(i):
        return ix[v[i]["head"]]

    assert all(pos(i) + 1 == pos(i + 1) for i in (0, 2, 4))
    assert (pos(9) - pos(1), pos(2) - pos(1), pos(4) - pos(3)) == (507, 528, 668)
    assert ix[FIX] == pos(3) + 1 and pos(3) < pos(14) < pos(4)


def expected(i, layout, invalid, command):
    strict = command == "strict"
    if command == "template":
        return invalid, ("m" if invalid else "r" if layout == "populated" else "")
    if layout == "file":
        if i in (0, 1, 2, 9):
            return strict, "wx"
        if i == 10:
            return invalid or strict, "wemx" if invalid else "wx"
        return True, "ex"
    if layout != "missing":
        return invalid, "em" if invalid else ""
    warn = i in (0, 3, 4, 8, 12, 13, 14)
    info = i in (5, 6, 7, 15)
    mismatch = invalid and i in (1, 2, 5, 8, 9)
    return mismatch or (strict and warn), "w" * warn + "i" * info + "em" * mismatch


def charts():
    v = {}
    marks = {}
    got = set()
    codes = dict(warning="w", info="i", error="e", mismatch="m", wrong_type="x", rendered="r")
    for r in records("helm-lint"):
        i, layout, z = r["order"], r["layout"], r["case"]
        assert v.setdefault(i, r["build"]) == r["build"]
        assert layout in ("missing", "empty", "populated", "file") and z in ("number", "string")
        assert marks.setdefault((layout, z), r["mark"]) == r["mark"]
        assert re.fullmatch(HEX * 64, r["mark"]) and r["copies"] == 2
        assert (i, layout, z) not in got
        got.add((i, layout, z))
        assert set(r["tests"]) == {"ordinary", "strict", "template"}
        for cmd, t in r["tests"].items():
            assert re.fullmatch(HEX * 64, t["output"])
            rc, flags = expected(i, layout, z == "number", cmd)
            assert t["rc"] == int(rc)
            assert all(t[k] is (c in flags) for k, c in codes.items())
    assert len(got) == 128 and len(set(marks.values())) == 8
    check_builds(v)
    return v


def suite(v):
    first = records("helm-lint-tests")
    second = records("helm-lint-retake")
    assert len(first) == len(second) == 62
    seen = set()
    overlay = {}
    fixtures = {}
    sig = {}
    passed = Counter()
    runs = {}
    for a, b in zip(first, second):
        assert a.keys() | {"masked", "extra", "addresses"} == b.keys()
        assert all(k == "receipt" or a[k] == b[k] for k in a)
        i, path, name, j = b["order"], b["path"], b["test"], b["replicate"]
        assert j in (1, 2)
        ref = b["revision"]
        x = (i, ref, path, name)
        assert (*x, j) not in seen
        seen.add((*x, j))
        assert runs.setdefault(x, b["masked"]) == b["masked"]
        assert ref == v[i]["head"] or (ref == FIX and i == 3)
        assert sig.setdefault((i, path), b["program"]) == b["program"]
        for mark in (
            a["receipt"],
            b["receipt"],
            b["masked"],
            b["program"],
            b["test_source"],
            b["original"],
        ):
            assert re.fullmatch(HEX * 64, mark)
        if i in (2, 3):
            assert path == "pkg/lint" and name == OLD_TEST and b["source"] == i
            assert fixtures.setdefault(ref, b["fixture"]) == b["fixture"]
            result = i == 2 or ref == FIX
        else:
            assert path in RULES and not b["fixture"]
            if i in (14, 15):
                assert name == EARLY and b["source"] == 15
                result = i == 15
            else:
                assert b["source"] == 5 and name in (MESSAGE, FILE, SCHEMA)
                result = (
                    name
                    in {4: {FILE}, 5: {FILE, MESSAGE, SCHEMA}, 7: {MESSAGE, FILE}, 8: {FILE}}[i]
                )
            assert overlay.setdefault((b["source"], path), b["test_source"]) == b["test_source"]
        assert (b["original"] == b["test_source"]) == (v[i]["head"] == v[b["source"]]["head"])
        assert b["passed"] is result
        assert b["extra"] is (i == 3 and not result)
        assert b["addresses"] == 3 * int(b["extra"])
        if result:
            passed[i] += 1
    old = fixtures[v[2]["head"]]
    assert old == fixtures[v[3]["head"]] and len(old) == 4
    path = "pkg/lint/rules/testdata/badcrdfile/templates/.gitkeep"
    assert fixtures[FIX] == {**old, path: "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"}
    assert len(sig) == 14 and len(runs) == 31
    assert passed == {2: 2, 3: 2, 15: 4, 4: 4, 5: 12, 7: 8, 8: 4}
    return sum(passed.values()) // 2


def examine():
    return suite(charts())


if __name__ == "__main__":
    print(
        "16 Helm builds, 384 chart conditions and",
        examine(),
        "of 31 selected test conditions passing, replicated",
    )
