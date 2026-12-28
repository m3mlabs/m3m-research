"""Check the SQS history as Git data alone. Never run the service or import a project."""

from pathlib import Path

from field_lab.history import digest, git
from review.citation_frame import PAPER
from review.verify import load

from .score import lines

MIRROR = Path(".cache/replay-v1/mirrors/getmoto__moto.git").resolve()
SOURCE = "moto/sqs/models.py"
PATTERNS = [
    "time.sleep(0.001)",
    "time.sleep(0.01)",
    "queue.wait_for_messages(wait_seconds_timeout)",
]


def rev(s):
    return git(MIRROR, "rev-parse", "--verify", s + "^{commit}").decode().strip()


def extract(head):
    oid = git(MIRROR, "rev-parse", head + ":" + SOURCE).decode().strip()
    blob = git(MIRROR, "cat-file", "blob", oid)
    rows = blob.split(b"\n")
    matches = [
        [n for n, line in enumerate(rows, 1) if line.strip() == s.encode()] for s in PATTERNS
    ]
    return dict(head=head, blob=oid, sha=digest(blob), matches=matches)


def data():
    ((later, x),) = [
        (k, v)
        for k, v in load("literal-search")["survivors"].items()
        if v["project"] == "getmoto/moto"
    ]
    earlier = x["earlier"]
    prior = rev(later + "^1")
    hits = {}
    for label, phrase in (
        ("general", "time.sleep("),
        ("specific", PATTERNS[1]),
        ("short", PATTERNS[0]),
    ):
        hits[label] = (
            git(
                MIRROR,
                "log",
                "--first-parent",
                "--no-ext-diff",
                "--no-textconv",
                "--format=%H",
                "-S" + phrase,
                prior,
                "--",
                SOURCE,
            )
            .decode()
            .splitlines()
        )
    (first,) = hits["general"]
    assert hits["specific"] == [earlier]
    allrows = [
        extract(r) for r in (rev(first + "^"), first, rev(earlier + "^"), earlier, prior, later)
    ]
    (line,) = allrows[-2]["matches"][1]
    blame = git(
        MIRROR,
        "blame",
        "--no-textconv",
        "--first-parent",
        "--porcelain",
        "-L",
        f"{line},{line}",
        prior,
        "--",
        SOURCE,
    )
    h, n, ln, q = blame.split(b"\n")[0].decode().split()
    assert (
        blame.rstrip().splitlines()[-1].strip() == PATTERNS[1].encode()
        and q == "1"
        and int(ln) == line
    )
    return dict(
        file=SOURCE,
        patterns=PATTERNS,
        snapshots=allrows,
        hits=hits,
        owner=h,
        start=int(n),
        line=line,
        receipt=digest(blame),
        messages=git(
            MIRROR,
            "log",
            "--first-parent",
            "--format=%H",
            "--regexp-ignore-case",
            "--grep=cpu",
            prior,
        )
        .decode()
        .splitlines(),
    )


if __name__ == "__main__":
    a = data()
    assert a == data()
    lines(PAPER / "moto-queue.jsonl", [a])
    print([q["matches"] for q in a["snapshots"]], a["hits"])
