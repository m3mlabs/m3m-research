"""Exact old coordinates, tie breaks, inserted/deleted text and selector logic."""

from replay_lab.catalog import LABELS

from .omissions import blocks, classify, summarize


def oracle(a, b, path="x", line=2):
    return blocks(a, b, dict(path=path, here=line))


def main():
    a = dict(x="a\nb\nc\n")
    for s in ["a\nc\n", "a\nx\nc\n", "a\nx\ny\nz\nc\n"]:
        b = dict(x=s)
        (ok, accepted), (change, old) = oracle(a, b)
        assert ok["role"] == "accepted" and b == accepted
        assert old == a and change["blocks"] == 1 and change["old_offset"] == 1
        assert not oracle(a, b, line=1) and not oracle(a, b, line=3)
    a = dict(y="text", x="a\nb\nc\nd\ne\nf")
    b = dict(y="head\ntext", x="a\nc\nd\nf\nnew")
    _, (_, linked), (other, second) = oracle(a, b)
    assert linked == dict(y=b["y"], x="a\nb\nc\nd\nf\nnew")
    assert second == dict(x=b["x"], y=a["y"]) and other["path"] == "y"
    b = dict(y="head\ntext", x="a\nc\nd\nf")
    _, (_, linked), (other, second) = oracle(a, b)
    assert linked == dict(y=b["y"], x="a\nb\nc\nd\nf")
    assert second == dict(x="a\nc\nd\ne\nf", y=b["y"]) and other["path"] == "x"
    spec = dict(spec={LABELS[0]: ["x"], LABELS[1]: ["y"]})
    before = dict(outcomes=dict(x="failed", y="passed", z="passed"), exit=1)
    for expected, cases in [
        ("passes", ()),
        ("new", ("x",)),
        ("new+prior", ("x", "y")),
        ("prior", ("y",)),
        ("other", ("z",)),
    ]:
        after = dict(
            outcomes={k: ("failed" if k in cases else "passed") for k in "xyz"},
            exit=int(bool(cases)),
        )
        stats = summarize(spec, before, after)
        assert classify(stats, stats) == expected and classify(stats, {}) == "unstable"
    print("Verified deletion, replacement, same-file preference, counts and instability.")


if __name__ == "__main__":
    main()
