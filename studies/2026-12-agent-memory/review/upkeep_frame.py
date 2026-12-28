"""Follow the first cited new line. Bind the address to the actual earlier assessment."""

import re

if __package__:
    from .other_claims import P, sha, tsv
    from .portfolios import read
else:
    from other_claims import P, sha, tsv
    from portfolios import read


def select():
    terms = {n: s.lower().split(",") for n, _, s, *_ in tsv("channel-targets.tsv")}
    landing = {x["n"]: x for x in read(P / "channel-landing.jsonl")}
    selected = [r for r in read(P / "channel-choices.csv") if r["main"] == "1" and r["land"] == "L"]
    assert len(selected) == 37
    for r in selected:
        raw = r["witnesses"].split(",")
        choices = [re.fullmatch(r"p(\d+)\.(\d+)([SIH])\+?\*?", key) for key in raw]
        code = min((m for m in choices if m), key=lambda m: m[3] == "H")
        n = int(r["n"])
        a = landing[n]
        v = a["groups"]["p"]["view"][int(code[1]) - 1]
        line = int(code[2])
        assert v["begin"] <= line <= v["end"] and v["target"] == r["landing"]
        fact = r["claim"] + (" " + r["reason"] if r["reason"] not in ("", "-") else "")
        text = fact + " Original decision in " + r["landing"] + "."
        yield (
            dict(
                n=n,
                project=r["project"],
                pos=int(r["position"]),
                landing=r["landing"],
                tip=r["tip"],
                at=int(r["integrated"]),
                code=code[0],
                hint=code[3] == "H",
                patch=line,
                reason=sha(text),
                passage=v["digest"],
            ),
            a["files"],
            text,
            terms[r["n"]],
        )


def anchors():
    out = read(P / "upkeep-sites.jsonl")
    assert len(out) == 37
    for r, (q, files, text, terms) in zip(out, select()):
        assert all(r[k] == v for k, v in q.items())
        assert r["path"] in files
        if r["style"] in ("header", "deleted"):
            assert r["line"] == 0 and not r["digest"] and not r["copies"]
        else:
            assert r["style"] in ("added", "context") and r["line"] >= 1
            assert re.fullmatch("[0-9a-f]{64}", r["digest"]) and r["copies"] >= 1
            assert max(1, r["line"] - 5) <= r["extend"] <= r["line"]
            if r["copies"] == 1:
                assert r["extend"] == r["line"]
        yield r, text, terms


if __name__ == "__main__":
    rows = list(anchors())
    print("Decisions", len(rows), "possible locations", sum(bool(r["line"]) for r, _, _ in rows))
