"""Export safe public study stimuli or a digest and an omission reason, never raw logs."""

import argparse
import re
from collections import Counter
from pathlib import Path

from review.memos import HIDDEN, MARKER, PRIVATE

from .effects import DEST, lines_of
from .packets import tag
from .prospective import instructions, read, record, schedule
from .score import get, lines


def approve(body, source, allowed=()):
    if not body:
        return "empty"
    screened = body
    for url in sorted(allowed, key=len, reverse=True):
        if re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+/issues/\d+#issuecomment-\d+", url):
            screened = screened.replace(url, "comment")
    if PRIVATE.search(body) or HIDDEN.search(body) or MARKER.search(screened):
        return "content screen"
    if re.search(r"@\w[\w-]{1,}|(?:\b(?:user|pass|token|private)[_ -]?key\b)", screened, re.I):
        return "identifier"

    def shingles(text):
        words = re.findall(r"\b\w+\b", text.casefold())
        return {tuple(words[j : j + 17]) for j in range(len(words) - 16)}

    if shingles(screened) & shingles(source):
        return "extended overlap"
    return ""


def forecast(folder):
    for row in schedule():
        _, text = instructions(folder, row)
        if not text:
            continue
        omitted = approve(text, read(folder, row))
        yield dict(
            id=row["id"],
            hash=tag(text),
            record_hash=tag(record(row, text)),
            text="" if omitted else text,
            omitted=omitted,
        )


def thread(folder):
    for row in lines_of("thread-notes"):
        k = row["id"]
        prior = folder / f"{row['number']:03d}"
        source = get(prior.with_suffix(".json"))
        text = get(prior.with_suffix(".handoff.json"))["note"]
        assert source["id"] == k and tag(text) == row["digest"] and (not text) == row["skipped"]
        comments = source["comments"]
        urls = [v["url"] for v in comments]
        evidence = source["request"] + "\n" + "\n".join(v["text"] for v in comments)
        omitted = approve(text, evidence, urls)
        yield dict(id=k, hash=tag(text), text="" if omitted else text, omitted=omitted)


def test():
    url = "https://github.com/AA/BB/issues/12#issuecomment-112345678901"
    assert not approve("The reviewer described this earlier. " + url, "Different input.", [url])
    assert approve("A public user @test raised a question.", "input")
    assert approve("Word " * 19, "Word " * 23) == "extended overlap"
    assert approve("https://example.invalid/user", "short")
    print("Disclosure rules tested")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("study", choices=["forecast", "thread", "test"])
    p.add_argument("--root", type=Path, default=Path(".."))
    args = p.parse_args()
    test()
    if args.study != "test":
        if args.study == "forecast":
            data = list(forecast(args.root / "predict"))
        else:
            data = list(thread(args.root / "thread-docs"))
            assert len(data) == 114
        assert len({r["id"] for r in data}) == len(data)
        assert all(not v["text"] or tag(v["text"]) == v["hash"] for v in data)
        lines(DEST / (args.study + "-text.jsonl"), data)
        print(len(data), "public notes", dict(Counter(v["omitted"] or "included" for v in data)))
