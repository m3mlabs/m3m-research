"""Rebuild native read comparisons from the study's pre-edit observations."""

if __package__:
    from .report_lookups import BINARY, P, frame, read
else:
    from report_lookups import BINARY, P, frame, read

CLIENTS = ("codex", "claude-code")


def far(size, near):
    a, b = near
    w = b - a + 1
    assert 1 <= a <= b <= size
    if max(a - 1, size - b) < w:
        return []
    i = 1 if a - 1 >= size - b else size - w + 1
    assert i + w - 1 < a or b < i
    return [i, i + w - 1]


def cases():
    saved = iter(read(P / "report-lookups.jsonl"))
    for t, d, plan, probes, ok in frame():
        if not ok:
            continue
        base = next(saved)
        assert base["n"] == t["n"] and base["cli"] == BINARY and base["reason"] == t["reason"]
        assert len(probes) == len(base["visits"])
        queue = []
        for p, r in zip(probes, base["visits"]):
            assert all(v == r[k] for k, v in p.items())
            source = p["ranges"]
            assert 1 <= len(source) <= 3
            control = far(p["lines"], source[0])
            assert len(r["base"]) == len(source) + 1
            assert ("new" in r) == (p["maintained"] == "updated")
            queue.append(
                dict(**p, distant=control, matched={k: r[k] for k in ["base", "new"] if k in r})
            )
        yield t, d, plan, queue
    assert not list(saved)


def commands(probe):
    # A new session and the read sequence for the file, the target and the control.
    count = len(CLIENTS) * (3 + len(probe["ranges"]) + 2 * int(bool(probe["distant"])))
    return (count + 1 + int(bool(probe["distant"]))) * len(probe["matched"])


if __name__ == "__main__":
    panel = [p for _, _, _, seq in cases() for p in seq]
    print(
        len(panel),
        "observations",
        sum(bool(p["distant"]) for p in panel),
        "controls",
        sum(commands(p) for p in panel),
        "probes and session starts",
    )
