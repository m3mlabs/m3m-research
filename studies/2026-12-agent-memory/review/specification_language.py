"""Check the two readings against dated versions. No reader outcomes are used."""

import csv
import re
from collections import defaultdict

from specification import digest, order, read_table
from verify import PAPER, records

PHASES = ("request", "comments", "late")
VERDICTS = ("D", "P", "N", "X", "B", "U")
SUPPORT = ("D", "B")
CONFLICT = ("X", "B")


def obligations():
    points = {
        int(r["number"]): r
        for r in read_table("target", ["number", "line", "basis", "requirement"])
    }
    assert set(points) == set(range(1, 168))
    cases = []
    for n, f in enumerate(order(), 1):
        cases.append(
            dict(
                number=n,
                id=f["id"],
                project=f["repo"],
                opened=f["created"],
                cut=f["available"],
                obligation=points[n]["requirement"],
                basis=points[n]["basis"],
            )
        )
    return cases


def phases(jobs):
    items = {r["id"]: r for r in jobs}
    seen = set()
    result = defaultdict(lambda: {p: [] for p in PHASES})
    for e in records("intent-frame"):
        if e["task"] not in items:
            continue
        case = items[e["task"]]
        assert e["cut"] == case["cut"] and e["at"] <= case["cut"] and not e["partial"]
        assert e["event"] not in seen
        seen.add(e["event"])
        phase = "late"
        if e["at"] < case["opened"]:
            assert e["kind"] in ("issue", "issue_comment")
            phase = "request" if e["kind"] == "issue" else "comments"
        result[case["number"]][phase].append(e)
    assert len(seen) == 1557 and len(result) == 167
    assert sum(bool(g["comments"]) for g in result.values()) == 114
    assert all(len(g["request"]) == 1 for g in result.values())
    return result


def path_of(ref, group):
    i, n = map(int, ref.split("."))
    (item,) = [r for r in group if r["event"] == i]
    assert 1 <= n <= item["lines"]
    return item


def rate(text, items):
    m = re.fullmatch(r"([DPNXBU])(!?)((?:\d+\.\d+)(?:,\d+\.\d+)*)?", text)
    assert m, text
    level, soft, entries = m.groups()
    assert not soft or level in SUPPORT
    refs = [] if not entries else entries.split(",")
    assert len(refs) == len(set(refs))
    for ref in refs:
        path_of(ref, items)
    if level in ("D", "P", "X", "B"):
        assert refs
    if level == "B":
        assert len(refs) >= 2
    if not items:
        assert level in ("N", "U")
    return level, bool(soft), refs


def combine(one, two, joint):
    if joint:
        assert "D" not in (one, two) and "B" not in (one, two) and one != "N" and two != "N"
    yes = joint or one in SUPPORT or two in SUPPORT
    no = one in CONFLICT or two in CONFLICT
    if yes:
        return "B" if no else "D"
    if no:
        return "X"
    if "U" in (one, two):
        return "U"
    if "P" in (one, two):
        return "P"
    return "N"


def parse(line, case, events):
    parts = line.split(" ")
    assert int(parts[0]) == case["number"]
    result = dict(case)
    issued = {}
    for i, key in enumerate(PHASES, 1):
        verdict, narrow, refs = rate(parts[i], events[key])
        result[key] = verdict
        result[key + "_events"] = len(events[key])
        result[key + "_sensitive"] = int(narrow)
        result[key + "_lines"] = ",".join(refs)
        for addr in refs:
            issued[addr] = path_of(addr, events[key])
        if refs:
            result[key + "_url"] = issued[refs[0]]["url"]
    joint = parts[4] in ("+", "!+")
    if joint:
        parts.pop(4)
    result["joint"] = int(joint)
    result["early"] = combine(result["request"], result["comments"], joint)
    early_firm = any(result[f] in SUPPORT and not result[f + "_sensitive"] for f in PHASES[:2])
    result["firm"] = int(early_firm or (joint and line.split()[4] == "+"))
    result["added"] = int(result["early"] not in SUPPORT and result["late"] in SUPPORT)
    result["review_events"] = sum(e["kind"] != "pr" for e in events["late"])
    if parts[4] != "-":
        m = re.fullmatch(r"([RV])(\d+\.\d+)>(\d+\.\d+)", parts[4])
        assert m
        kind, alternative, chosen = m.groups()
        assert result["late"] in SUPPORT
        before = path_of(alternative, events["late"])
        after = path_of(chosen, events["late"])
        assert (before["at"], before["event"], int(alternative.split(".")[1])) <= (
            after["at"],
            after["event"],
            int(chosen.split(".")[1]),
        )
        assert before["kind"] != "pr" or after["kind"] != "pr"
        result.update(
            decision=kind,
            alternative=alternative,
            chosen=chosen,
            choice_date=after["at"],
            alternative_url=before["url"],
            chosen_url=after["url"],
        )
    else:
        result.update(
            decision="-",
            alternative="",
            chosen="",
            choice_date=None,
            alternative_url="",
            chosen_url="",
        )
    reason = " ".join(parts[5:])
    assert len(reason) > 28 and reason.endswith(".") and "\t" not in reason
    result["reason"] = reason
    return result


def again(first):
    def needed(row):
        return row["early"] in CONFLICT or row["decision"] != "-"

    take = [r for r in first if needed(r)]
    choices = sorted(
        [r for r in first if not needed(r)], key=lambda r: digest("specimen|" + r["id"])
    )
    choose = take + choices[:40]
    return [r["number"] for r in sorted(choose, key=lambda r: digest("again-spec|" + r["id"]))]


def entries(stage):
    all_lines = []
    for p in sorted((PAPER / "obligations").glob(stage + "-*.tsv")):
        assert p.stem == f"{stage}-{len(all_lines) + 1:03d}"
        lines = list(
            csv.reader(
                p.read_text(encoding="utf8").splitlines(), delimiter="\t", quoting=csv.QUOTE_NONE
            )
        )
        assert all(
            len(row) == 2 and int(row[0]) == len(all_lines) + j for j, row in enumerate(lines, 1)
        )
        all_lines.extend(row[1] for row in lines)
    return all_lines


def read(stage, jobs, events, seq, partial=False):
    packed = entries(stage)
    if not partial:
        assert len(packed) == len(seq)
    assert len(packed) <= len(seq)
    return [parse(text, jobs[n - 1], events[n]) for n, text in zip(seq, packed)]


if __name__ == "__main__":
    a = order()
    groups = phases(
        [
            dict(id=r["id"], number=j, opened=r["created"], cut=r["available"])
            for j, r in enumerate(a, 1)
        ]
    )
    print(len(groups), "assignments", sum(len(r["late"]) for r in groups.values()), "late events")
