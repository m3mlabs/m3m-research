"""Eight paired display modifications and a small fixed repeat sample."""

import re
from random import Random

if __package__:
    from .ratify_frame import TERMS, tag
    from .receipt_frame import EMPTY, HEADING, ORDERS, WORK, N, message, population, schedule
else:
    from ratify_frame import TERMS, tag
    from receipt_frame import EMPTY, HEADING, ORDERS, WORK, N, message, population, schedule

ARMS = (
    "quiet",
    "plain",
    "plain_focus",
    "other_archive",
    "other_current",
    "index_preserve",
    "index_obsolete",
    "filter_copy",
)
REPEATS = ("again_archive", "again_current")
SIZE = N * len(ARMS) + 64
PREVIOUS = {q["id"]: q["display"] for q in schedule()}


def choose():
    groups = {}
    for uid, q in population().items():
        groups.setdefault((q["domain"], PREVIOUS[uid]), []).append(uid)
    assert len(groups) == 16 and all(len(g) == 40 for g in groups.values())
    return {
        uid for ids in groups.values() for uid in sorted(ids, key=lambda k: tag("quiet|" + k))[:2]
    }


def allocation():
    earlier = choose()
    assert len(earlier) == 32
    rng = Random(789452)
    frame = population()
    pos = 0
    for start in range(0, N, 8):
        indices = list(range(start, start + 8))
        rng.shuffle(indices)
        for i in indices:
            uid = f"h{i:03d}"
            q = frame[uid]
            names = list(ARMS)
            if uid in earlier:
                names.extend(REPEATS)
            rng.shuffle(names)
            for name in names:
                pos += 1
                order = PREVIOUS[uid]
                if name.startswith("other_"):
                    order = ORDERS[1 - ORDERS.index(order)]
                if name in ARMS[:3]:
                    order = "worklog_only"
                yield dict(
                    id=uid,
                    seq=pos,
                    domain=q["domain"],
                    arm=name,
                    seed=q["seed"] + 520000,
                    display=order,
                    original=PREVIOUS[uid],
                )
    assert pos == SIZE


def register(d, text):
    account, _, owner = d["account"]
    assert ",".join(d["account"]) in text
    lines = []
    for key in d["keys"]:
        docs = re.findall(
            r"\b([FJ]\d{4}-\d+) \| (2026-\d\d-\d\d) \| "
            + re.escape(
                owner
                + " | "
                + d["domain"]
                + " | approved\nProduction requirement for "
                + key
                + " ("
            ),
            text,
        )
        mems = re.findall(
            re.escape("\n  " + account + " signed off " + key + " on ")
            + r"(2026-\d\d-\d\d) \(([FJ]\d{4}-\d+)\)\.",
            text,
        )
        assert len(docs) == len(mems) == 1
        [(old, a), (latest, b)] = sorted([docs[0][::-1], mems[0]])
        assert old < latest and a != b
        lines.append(f"{key} — latest {b} ({latest}), earlier {a} ({old})")
    assert len(lines) == 2
    return "\n".join(lines)


def display(d, row):
    arm, order = row["arm"], row["display"]
    assert arm in ARMS + REPEATS
    if arm in ARMS[:3]:
        assert order == "worklog_only"
        msgs = message(d, "focus" if arm == "plain_focus" else "archive", ORDERS[0])
        body = msgs[1]["content"]
        suffix = "\n\n" + HEADING + EMPTY
        assert body.endswith(suffix)
        body = body[: -len(suffix)]
        assert body.count(TERMS + "\n\n") == 1 and HEADING not in body
        if arm != "quiet":
            body = body.replace(TERMS + "\n\n", "")
            assert "m3m" not in body.lower() and "m3m" not in msgs[0]["content"].lower()
        msgs[1]["content"] = body
        return msgs
    if arm.startswith(("other_", "again_")):
        return message(d, arm.split("_")[1], order)
    if arm == "filter_copy":
        msgs = message(d, "filter", order)
        assert msgs[1]["content"].count(d["confirmed"]) == 1
        msgs[1]["content"] = msgs[1]["content"].replace(d["confirmed"], d["quote"])
        return msgs
    msgs = message(d, arm.split("_")[1], order)
    body = msgs[1]["content"]
    where = min(body.index(WORK), body.index(HEADING))
    msgs[1]["content"] = body[:where] + register(d, body) + "\n\n" + body[where:]
    return msgs
