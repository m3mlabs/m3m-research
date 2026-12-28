"""Rank the original reports using only later changes and earlier public messages."""

import argparse
from collections import defaultdict
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.citation_frame import sha
from review.report_frame import P, projects, read

from .backrefs import entries, visible
from .citation_patches import independent, project
from .citation_search import tokens
from .score import lines


def build_index(data, words):
    postings = defaultdict(list)
    lengths = []
    for i, body in enumerate(data):
        bag = tokens(body)
        lengths.append(sum(bag.values()))
        for word, count in bag.items():
            if word in words:
                postings[words[word]].append([i, count])
    return dict(lengths=lengths, postings=[[j, x] for j, x in sorted(postings.items())])


def collect(repo, unit, bodies):
    name, events, revs, ids, messages, examples = unit
    positions = sorted(set(v["pos"] for v in examples))
    patch = project(repo, dict(project=name, reviews=positions), revs)
    terms = set()
    for i in positions:
        n, key, bag = independent(repo, revs, i)
        assert patch["manifest"][i][:2] == [n, key]
        terms.update(bag)
    ordered = sorted(w.decode("ascii") for w in terms)
    assert [sha(s) for s in ordered] == patch["hashes"]
    words = {s: i for i, s in enumerate(ordered)}
    msg = []
    for i, (rev, when, text) in enumerate(entries(repo, revs[positions[-1] - 1])):
        assert events[i][:2] == [rev, when]
        msg.append(visible(text))
    assert len(msg) == positions[-1]
    chat = []
    for m in messages:
        text = bodies[m["event"] - 1]
        assert sha(text) == m["scrubbed"]
        chat.append(text)
    return dict(
        project=name,
        patch=patch,
        git=build_index(msg, words),
        talk=build_index(chat, words),
        event_ids=[m["event"] for m in messages],
    )


def run(root):
    repos = {q: r for q, r, _ in repositories(RAW)}
    base = root / "questions"
    bodies = read(base / "bodies.jsonl")
    assert len(bodies) == 33434
    data = []
    for i, unit in enumerate(projects(), 1):
        name = unit[0]
        path = base / "channels/report-index" / (name.replace("/", "__") + ".jsonl")
        if not path.is_file():
            lines(path, [collect(repos[name], unit, bodies)])
        (item,) = read(path)
        assert item["project"] == name
        data.append(item)
        print("Indexed", i, "of 16", len(item["patch"]["manifest"]), flush=True)
    lines(P / "report-index.jsonl", data)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    run(p.parse_args().root)
