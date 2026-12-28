"""Cross-check independent scoring on every complete choice vector and malformed outputs."""

from itertools import product

from paper_lab.judge import evaluate
from review.verify import load, recompute_answer

data = load("behavior-key")
count = 0
for h in load("schedule")["assignments"]:
    rows = data["records"][h["id"]]
    specs = data["fields"][h["domain"]]
    for states in product(range(2), repeat=6):
        obs = [
            dict(
                wire={
                    s["key"]: s["results"][b][s["inputs"].index(row[s["source"]])]
                    for s, b in zip(specs, states)
                },
                exact=True,
                mutation=False,
            )
            for row in rows
        ]
        valid, m = recompute_answer(specs, rows, obs)
        assert valid == 1 and list(map(int, m.values())) == list(states)
        e = evaluate(h, obs)
        assert e["form"] and e["policy"] == list(states)
        count += 1
    bad = [dict(error="failure") for _ in rows]
    assert recompute_answer(specs, rows, bad) == (0, {s["key"]: "" for s in specs})
    assert not evaluate(h, bad)["form"] and evaluate(h, bad)["policy"] == [None] * 6
    obs[0]["mutation"] = True
    obs[0]["wire"][specs[0]["key"]] = None
    ok, m = recompute_answer(specs, rows, obs)
    assert ok == 0 and m[specs[0]["key"]] == ""
    assert not evaluate(h, obs)["form"] and evaluate(h, obs)["policy"] == [None, 1, 1, 1, 1, 1]
assert count == 12288
print(count, "valid vectors and 384 malformed panels agree")
