"""Small-multiple plots and consistent labels for the registered outcomes."""

import math
from functools import lru_cache

from .layout import (
    DIM,
    FAINT,
    HEAVY,
    INK,
    LIGHT,
    LINE,
    MONO,
    SANS,
    TEAL,
    TW,
    WARM,
    L,
    R,
    data,
    diff,
)

DESIGNS = {
    "A1": ("contracts", 128, 60),
    "A2": ("contracts", 64, 60),
    "B": ("contracts", 96, 60),
    "H1": ("handoff", 64, 40),
    "H2": ("handoff", 64, 40),
    "S": ("joined", 64, 20),
    "C": ("inline", 64, 20),
    "F": ("field", 59, 20),
}
for study, n in [("local", 167), ("direct", 167), ("strong", 167), ("triage", 114)]:
    for other in ("archive", "source"):
        DESIGNS[study + "-" + other] = (study, n, 40)


@lru_cache(maxsize=None)
def result(study):
    return data(study + "-results")


def point(code):
    study, n, inv = DESIGNS[code]
    source = result(study)
    if study in ("contracts", "handoff", "joined"):
        rec = source["comparisons"][code]["primary"]
    elif code == "C":
        rec = source["scores"]["expired"]
    elif code == "F":
        rec = source["questions"]["inherited_vs_reset"]["resolved"]
    elif study == "triage":
        rec = source["comparisons"]["summary_minus_" + code.split("-")[1]]["main"]
    else:
        rec = source["questions"]["summary_vs_" + code.split("-")[1]]["resolved"]
    assert rec["n"] == n and abs(rec["alpha"] * inv - 1) < 1e-8
    assert rec["gained"] + rec["lost"] + rec["tied"] == n
    assert rec["lower"] <= rec["mean"] <= rec["upper"]
    return rec


def span(q):
    return f"{diff(q['lower'])} to {diff(q['upper'])}"


def limits(records, step):
    lo = min(q["lower"] for q in records) * 100
    hi = max(q["upper"] for q in records) * 100
    a = min(-step, math.floor(lo / step) * step)
    c = max(step, math.ceil(hi / step) * step)
    return a, c


def forest(b, items, *, step=20, shade=None, dy=29, header="Comparison", label_width=146):
    """Each item consists of a label and the result dictionary or its study key."""
    records = [point(q) if isinstance(q, str) else q for _, q in items]
    left, right = limits(records, step)
    x0 = L + label_width + 44
    x1 = R - 130
    origin = b.y + 22
    bottom = origin + dy * len(items)

    def axis(x):
        return x0 + (x1 - x0) * (x - left) / (right - left)

    b.line(L, b.y, R, b.y, INK, 0.7)
    b.text(L + 3, b.y + 14, header, HEAVY, 8.5, DIM)
    b.text(x0 - 19, b.y + 14, "Jobs", HEAVY, 8.5, DIM, "right")
    b.text(R - 90, b.y + 14, "Effect", HEAVY, 8.5, DIM, "right")
    b.text(R - 2, b.y + 14, "Interval", HEAVY, 8.5, DIM, "right")
    b.line(L, origin, R, origin, LINE)
    if shade:
        assert left <= shade[0] < shade[1] <= right
        b.rect(axis(shade[0]), origin, axis(shade[1]) - axis(shade[0]), bottom - origin, LIGHT)
    stride = math.ceil(25 * (right - left) / (step * (x1 - x0)))
    for tick in range(left, right + 1, step):
        if tick % (step * stride):
            continue
        x = axis(tick)
        b.line(x, origin, x, bottom, DIM if tick == 0 else LINE, 0.85 if tick == 0 else 0.45)
        b.text(x, b.y + 14, f"{tick:+d}" if tick else "0", MONO, 8.1, DIM, "middle")
    for i, ((label, _), q) in enumerate(zip(items, records, strict=True)):
        m = q["mean"]
        color = WARM if m < -1e-8 else TEAL if m > 1e-8 else INK
        y = origin + dy * (i + 0.5)
        b.text(L + 3, y + 3.3, label, SANS, 9.35, INK, limit=label_width - 4)
        b.text(x0 - 19, y + 3.3, q["n"], MONO, 9.5, INK, "right", limit=26)
        b.text(R - 90, y + 3.3, diff(m), HEAVY, 9.5, color, "right", limit=36)
        b.text(R - 2, y + 3.2, span(q), SANS, 8.9, INK, "right", limit=83)
        x, a, z = (axis(q[key] * 100) for key in ("mean", "lower", "upper"))
        b.line(a, y, z, y, color, 1.55)
        b.line(a, y - 3.4, a, y + 3.4, color, 1.1)
        b.line(z, y - 3.4, z, y + 3.4, color, 1.1)
        b.dot(x, y, 3.6, color)
        b.line(L, y + dy / 2, R, y + dy / 2, LINE)
    b.line(L, bottom, R, bottom, INK, 0.7)
    b.y = bottom + 4


def moves(b, entries):
    """Count job-level wins, losses and ties. Use area only to encode the counts."""
    x0, x1 = L + 133, R - 126
    y = b.y
    b.line(L, y, R, y, INK)
    b.text(L + 4, y + 15, "Paired outcomes", HEAVY, 8.4, DIM)
    for idx, (label, col) in enumerate([("Worse", WARM), ("Same", DIM), ("Better", TEAL)]):
        b.text(R - 84 + 40 * idx, y + 15, label, HEAVY, 8.4, col, "right")
    y += 23
    b.line(L, y, R, y, LINE)
    for label, q in entries:
        q = point(q) if isinstance(q, str) else q
        b.text(L + 4, y + 15, label, SANS, 9.3, INK, limit=x0 - L - 9)
        x = x0
        for idx, (key, col) in enumerate([("lost", WARM), ("tied", FAINT), ("gained", TEAL)]):
            v = q[key]
            w = v * (x1 - x0) / q["n"]
            if v:
                b.rect(x, y + 8, w, 8, col)
            x += w
            b.text(R - 84 + 40 * idx, y + 15, v, MONO, 9.5, INK, "right")
        assert abs(x - x1) < 1e-6
        y += 24
        b.line(L, y, R, y, LINE)
    b.line(L, y, R, y, INK)
    b.y = y + 4


def rates(b, entries, *, label="Reading", one="With record", two="Comparison", compact=False):
    """Observed paired proportions use only actually executed pairs."""
    items = []
    for name, x in entries:
        x = point(x) if isinstance(x, str) else x
        pairs = x.get("observed_pairs", x["n"])

        def show(arm):
            if pairs == 0:
                return "-"
            v = x.get(arm, x.get("observed_" + arm))
            return f"{100 * v:.1f}%"

        row = [name, pairs, show("treatment"), show("comparator"), diff(x["mean"]), span(x)]
        if not compact:
            row.append("<0.001" if x["sign_flip"] < 0.001 else f"{x['sign_flip']:.3f}")
        items.append(row)
    widths = [147, 40, 73, 79, 51, 92] if compact else [113, 40, 67, 72, 48, 93, 49]
    assert sum(widths) == TW
    b.grid(
        [label, "Pairs", one, two, "Effect", "Interval"] + ([] if compact else ["Sign p"]),
        items,
        widths,
        size=9.15,
        hs=8.1,
        dy=22,
        accent=4,
    )
