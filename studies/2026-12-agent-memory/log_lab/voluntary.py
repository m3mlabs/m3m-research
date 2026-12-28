"""Distinguish tool availability, issuing a command, and a durable change."""

import argparse
import re
import shlex
from collections import Counter, defaultdict

from forward_lab.archive import load
from forward_lab.branch import DIAGNOSTIC
from forward_lab.crossover import load_pairs
from forward_lab.reader_archive import load_readers
from native_lab.bundle import require

from .archive import CASE, assignments
from .frame import emit

READS = {"lookup", "show", "status", "review", "drift"}
WRITES = {"link", "update", "retire", "confirm"}


def commands(action):
    # The frozen clients used simple Bash lists. Split at real command boundaries
    # so quoted examples and arguments containing semicolons do not count.
    lex = shlex.shlex(action, posix=True, punctuation_chars="&;|\n")
    lex.whitespace = " \t\r"
    lex.whitespace_split = True
    part = []
    for token in [*lex, ";"]:
        if re.fullmatch(r"[&;|\n]+", token):
            if len(part) >= 2 and part[0] == "m3m" and not {"-h", "--help"}.intersection(part):
                yield part[1]
            part = []
        else:
            part.append(token)


def behavior(r):
    queried, written, skill, refused = [], [], [], []
    for pos, t in enumerate(r["tools"], 1):
        a = t["action"]
        if t["tool"] == "Skill" or "SKILL.md" in a:
            skill.append(pos)
        if t["tool"] != "Bash" or "m3m " not in a:
            continue
        verbs = list(commands(a))
        if READS.intersection(verbs):
            queried.append(pos)
        if WRITES.intersection(verbs):
            written.append(pos)
            if DIAGNOSTIC in t["result"]:
                refused.append(pos)
    old = {n["id"]: n["reason"] for n in r["initial"]}
    new = {n["id"]: n["reason"] for n in r["after"]}
    added = [k for k in new if k not in old]
    changed = [k for k in old if k in new and new[k] != old[k]]
    return dict(
        case=r["case"],
        model=r["model"],
        arm=r["arm"],
        query=queried,
        skill=skill,
        write=written,
        blocked=refused,
        added=added,
        changed=changed,
        removed=sorted(old.keys() - new.keys()),
    )


def summarize(rows):
    stats = defaultdict(Counter)
    for r in rows:
        s = stats[r["model"]]
        s["sessions"] += 1
        for key in ("query", "skill", "write", "blocked", "added", "changed", "removed"):
            s[key] += bool(r[key])
    for model, s in stats.items():
        s["tasks"] = len({r["case"] for r in rows if r["model"] == model})
        s["write_tasks"] = len({r["case"] for r in rows if r["model"] == model and r["write"]})
    return {k: dict(v) for k, v in stats.items()}


def previous():
    pool = set(assignments()) - {CASE}
    readers = [r for r in load_readers() if not r["repeat"] and r["case"] in pool]
    invited = load_pairs()
    for group in readers, invited:
        pairs = defaultdict(list)
        for r in group:
            pairs[r["case"], r["arm"]].append(r)
        for left, right in pairs.values():
            require(
                {left["model"], right["model"]} == {"sol", "sonnet"}
                and left["initial"] == right["initial"],
                "Unpaired inherited states",
            )
    blocks = dict(
        review=[r for r in load() if r["arm"] == "usual"],
        invited=invited,
        code=readers,
        omission=[r for r in readers if r["arm"] == "omit"],
    )
    result = {}
    for name, group in blocks.items():
        rows = [behavior(r) for r in group]
        result[name] = dict(totals=summarize(rows), rows=rows)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    data = previous()
    emit("previous", data, p.parse_args().verify)
    for k, v in data.items():
        print(k, v["totals"])
