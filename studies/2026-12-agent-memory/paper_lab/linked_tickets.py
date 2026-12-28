"""Replay ticket addresses from the pinned files. No web or code execution."""

from replay_lab.sources import RAW, repositories
from review.linked_tickets import URL, P, frame
from review.upkeep_frame import sha

from .score import lines
from .watch_history import read


def collect():
    repos = {k: r for k, r, _ in repositories(RAW)}
    for n, v, s, entries in frame():
        items = []
        for role, rev, present, at in entries:
            body = read(repos[v["project"]], s, rev, present)
            item = dict(rev=rev, role=role, lines=len(body), hash=sha("\n".join(body)))
            if role == "at":
                item["anchor"] = sha(body[s["line"] - 1])
                window = range(max(1, s["line"] - 10), min(s["line"] + 10, len(body)) + 1)
                targets = sorted(set(t for i in window for t in URL.findall(body[i - 1])))
            else:
                window = range(1, len(body) + 1)
            item["found"] = {
                t: [i for i in window if t in URL.findall(body[i - 1])] for t in targets
            }
            items.append(item)
        yield dict(n=n, items=items)


if __name__ == "__main__":
    lines(P / "linked-addresses.jsonl", list(collect()))
