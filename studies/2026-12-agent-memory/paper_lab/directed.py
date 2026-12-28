"""Make dated, byte-addressed source receipts for a second look at 76 propositions."""

import argparse
import csv
import json
import re
from functools import lru_cache
from pathlib import Path
from urllib.parse import quote

from field_lab.history import digest, git, show
from replay_lab.sources import RAW, repositories
from review.before_frame import PAPER

BASE = PAPER / "questions"


def plan():
    return {
        r["number"]: r
        for r in map(json.loads, (PAPER / "before-question.jsonl").read_text().splitlines())
    }


def readings():
    out = {}
    for file in sorted(BASE.glob("directed-*.tsv")):
        with file.open() as f:
            for n, level, flag, source, why in csv.reader(
                f, delimiter="\t", quoting=csv.QUOTE_NONE
            ):
                assert int(n) not in out
                out[int(n)] = (level, flag, source, why)
    return out


@lru_cache(None)
def repos():
    return {p: t for p, t, _ in repositories(RAW)}


@lru_cache(None)
def identify(repo, code, base):
    assert re.fullmatch("[a-f0-9]{7,40}", code)
    rev = show(repo, "rev-parse", "--verify", code + "^{commit}")
    assert rev == base or show(repo, "merge-base", rev, base) == rev
    when = int(show(repo, "log", "-1", "--format=%ct", rev))
    return rev, when


def piece(raw, a, b):
    lines = raw.split(b"\n")
    if lines[-1] == b"":
        lines.pop()
    assert 1 <= a <= b <= len(lines), (a, b, len(lines))
    selected = b"\n".join(lines[a - 1 : b])
    if b < len(lines) or raw.endswith(b"\n"):
        selected += b"\n"
    return dict(first=a, last=b, sha=digest(raw), selected=digest(selected), lines=len(lines))


def from_git(r, key):
    repo = repos()[r["project"]]
    code, _, address = key.rpartition("@")
    rev, t = identify(repo, code or r["base"], r["base"])
    assert t < r["cut"]
    url = "https://github.com/" + r["project"]
    details = dict(time=t, commit=rev)
    if address == "~":
        data = git(repo, "cat-file", "commit", rev).split(b"\n\n", 1)[1]
        return dict(details, kind="message", url=url + "/commit/" + rev, sha=digest(data))
    path, numbers = address.rsplit(":", 1)
    assert not path.startswith(("-", "/")) and ".." not in Path(path).parts
    assert re.fullmatch(r"[1-9]\d*(-[1-9]\d*)?", numbers)
    a, *end = map(int, numbers.split("-"))
    b = end[0] if end else a
    obj = show(repo, "rev-parse", "--verify", f"{rev}:{path}")
    assert re.fullmatch("[a-f0-9]{40}", obj)
    data = git(repo, "cat-file", "blob", obj)
    suffix = f"#L{a}" + (f"-L{b}" if b > a else "")
    link = f"{url}/blob/{rev}/{quote(path)}{suffix}"
    return dict(details, kind="file", url=link, path=path, blob=obj, **piece(data, a, b))


def from_body(r, key, root, events):
    doc, nums = key.split(":")
    a, *end = map(int, nums.split("-"))
    b = end[0] if end else a
    if doc.startswith("E"):
        p = events[int(doc[1:]) - 1]
        assert p["event"] == int(doc[1:])
        raw = json.loads(bodies(root)[p["event"] - 1]).encode()
        assert digest(raw) == p["scrubbed"]
        return dict(kind="event", event=p["event"], time=p["at"], url=p["url"], **piece(raw, a, b))
    rec = json.loads((root / "questions" / "host" / (doc + ".json")).read_text())
    assert rec["id"] == int(doc[1:])
    raw = rec.pop("body").encode()
    return dict(kind="web", **rec, **piece(raw, a, b))


@lru_cache(None)
def bodies(root):
    return (root / "questions" / "bodies.jsonl").read_text().splitlines()


def materials(r, source, root, events):
    for k in source.split():
        if re.match(r"[EW]\d+:", k):
            row = from_body(r, k, root, events)
        else:
            row = from_git(r, k)
        assert row["time"] < r["cut"], (row["url"], row["time"], r["cut"])
        yield dict(number=r["number"], key=k, **row)


def check(root, only=None):
    records = plan()
    events = list(map(json.loads, (PAPER / "intent-frame.jsonl").read_text().splitlines()))
    labels = readings()
    items = []
    if not only:
        assert list(labels) == list(records)
    for n in only or records:
        r = records[n]
        kind, flag, source, why = labels[n]
        assert kind in ("G", "A", "W", "I", "U")
        assert flag in ("-", "contrary", "changed", "narrow")
        assert (
            len(why) >= 36
            and why.endswith(".")
            and len(set(source.split())) == len(source.split()) > 0
        )
        proof = list(materials(r, source, root, events))
        kinds = {t["kind"] for t in proof}
        if kind in ("G", "A", "W"):
            assert kinds & dict(G={"message", "file"}, A={"event"}, W={"web"})[kind]
        items.extend(proof)
    return items


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--only", type=int, nargs="+")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    data = check(args.root, args.only)
    if not args.only:
        raw = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in data)
        dest = PAPER / "directed-files.jsonl"
        if args.write:
            dest.write_text(raw)
        else:
            assert dest.read_text() == raw
    print("Checked", len(data), "dated sources.")
