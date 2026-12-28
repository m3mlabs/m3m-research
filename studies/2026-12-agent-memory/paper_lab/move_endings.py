"""After seeing four discrepancies, check retained text ignoring line terminators in every case."""

from collections import defaultdict

from replay_lab.sources import RAW, repositories
from review.citation_frame import PAPER
from review.move_sample import validate

from .move_trial import digest
from .moves import blobs, records
from .score import lines


def separate(x):
    for k, end in [("crlf", b"\r\n"), ("lf", b"\n")]:
        if x.endswith(end):
            return k, x[: -len(end)]
    return "none", x


def examine(item, files):
    p = item["site"]
    current = records(files[item["current"]])
    old = current[p["at"] - 1]
    assert digest(old) == p["digest"]
    kind, body = separate(old)
    before = [i for i, v in enumerate(current, 1) if separate(v)[1] == body]
    tail = records(files[item["latest"]]) if item["fate"] == "edit" else []
    assert tail.count(old) == p["later"]
    after = [[i, separate(v)[0]] for i, v in enumerate(tail, 1) if separate(v)[1] == body]
    return dict(
        uid=item["uid"],
        digest=p["digest"],
        text=digest(body),
        kind=kind,
        before=before,
        after=after,
    )


def records_for_sample():
    groups = defaultdict(list)
    for row in validate():
        groups[row["project"]].append(row)
    repos = {n: m.resolve() for n, m, _ in repositories(RAW)}
    for name, items in groups.items():
        ids = {r["current"] for r in items} | {r["latest"] for r in items if r["fate"] == "edit"}
        _, files = blobs(repos[name], ids)
        assert ids == files.keys()
        for r in items:
            yield examine(r, files)


if __name__ == "__main__":
    assert [separate(v) for v in (b"z\r\n", b"z\n", b"z\r", b"z")] == [
        ("crlf", b"z"),
        ("lf", b"z"),
        ("none", b"z\r"),
        ("none", b"z"),
    ]
    result = list(records_for_sample())
    assert len(result) == 727
    lines(PAPER / "moves-content.jsonl", result)
