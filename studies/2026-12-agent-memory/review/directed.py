"""Check dated references for each proposition and compare with the masked shortlists."""

import argparse
import csv
import json
import re
from collections import Counter, defaultdict
from urllib.parse import quote

from before_search import panels
from threads import P, check, read, rows
from ticket_paths import emit_table

HOST = "https://github.com/"
LEVELS = "GAWIU"


def design(cases):
    out = {}
    for file in sorted((P / "questions").glob("directed-*.tsv")):
        assert file.stem == f"directed-{len(out) + 1:04d}"
        with file.open(encoding="utf-8", newline="") as f:
            for i, level, warning, source, basis in csv.reader(
                f, delimiter="\t", quoting=csv.QUOTE_NONE
            ):
                assert int(i) == cases[len(out)]["number"] and int(i) not in out
                assert level in list(LEVELS)
                assert warning in {"-", "narrow", "contrary", "changed"}
                keys = source.split()
                assert keys and len(keys) == len(set(keys))
                assert len(basis) >= 36 and basis.endswith(".")
                out[int(i)] = (level, warning, keys, basis)
    assert len(out) == len(cases) == 76
    return out


def hexd(s, n=64):
    return bool(re.fullmatch(r"[0-9a-f]+", s)) and len(s) == n


def receipt(item, case, events):
    k = item["key"]
    kind = item["kind"]
    page = item["url"]
    assert item["number"] == case["number"]
    assert kind in {"file", "event", "web", "message"}
    assert 0 < item["time"] < case["cut"]
    assert hexd(item["sha"]) and page.startswith(HOST)
    if kind in ("message", "file"):
        prefix, _, k = k.rpartition("@")
        rev = item["commit"]
        assert hexd(rev, 40)
        if prefix:
            assert len(prefix) >= 7 and rev.startswith(prefix)
        else:
            assert rev == case["base"] and item["time"] == case["time"]
        root = HOST + case["project"]
        if kind == "message":
            assert k == "~" and page == root + "/commit/" + rev
            return
    first, last = item["first"], item["last"]
    assert 1 <= first <= last <= item["lines"] and hexd(item["selected"])
    name, sep, t = k.rpartition(":")
    assert sep and (t == f"{first}-{last}" or first == last and t == str(first))
    if kind == "file":
        assert (
            name == item["path"] and not name.startswith(("-", "/")) and ".." not in name.split("/")
        )
        assert hexd(item["blob"], 40)
        suffix = f"#L{first}" + (f"-L{last}" if last > first else "")
        assert page == root + "/blob/" + rev + "/" + quote(name) + suffix
    elif kind == "event":
        n = item["event"]
        ev = events[n - 1]
        assert name == f"E{n}" and n == ev["event"]
        assert ev["scrubbed"] == item["sha"] and page == ev["url"] and item["time"] == ev["at"]
    else:
        assert name == f"W{item['id']}" and 0 < item["created"] <= item["time"]
        assert re.fullmatch(
            r"https://github\.com/[\w.-]+/[\w.-]+/(?:issues|pull)/[0-9]+(?:#(?:issuecomment-|discussion_r)[0-9]+)?",
            page,
        )
        if "#" in page:
            assert page.endswith(str(item["id"]))


def table(cases, sources, labels, baseline):
    events = rows("intent-frame")
    assert len(baseline) == len(cases)
    remaining = iter(sources)
    seen = {}
    for case, earlier in zip(cases, baseline):
        n = case["number"]
        level, warning, keys, basis = labels[n]
        assert all(
            str(case[k]) == earlier[k]
            for k in ("number", "project", "kind", "cut", "question", "answer")
        )
        kinds = Counter()
        for key in keys:
            item = next(remaining)
            assert item["key"] == key
            receipt(item, case, events)
            kinds[item["kind"]] += 1
            identity = (item["kind"], item.get("id", item.get("event", item["url"].split("#")[0])))
            value = (item["time"], item["sha"], item.get("lines"))
            assert seen.setdefault(identity, value) == value
        if level == "G":
            assert kinds["file"] + kinds["message"]
        if level == "W":
            assert kinds["web"]
        if level == "A":
            assert kinds["event"]
        wins = {
            k: int(earlier[k] in ("D", "J")) for k in ("request", "informed", "either", "earlier")
        }
        success = int(level in ("G", "A", "W"))
        before = max(wins.values())
        yield dict(
            number=n,
            project=case["project"],
            kind=case["kind"],
            leading=case["leading"],
            **wins,
            prior=before,
            level=level,
            verified=success,
            added=int(success > before),
            lost=int(success < before),
            warning=warning,
            sources=len(keys),
            basis=basis,
        )
    assert next(remaining, None) is None


def summary(panel):
    levels = Counter(x["level"] for x in panel)
    total = {
        k: sum(r[k] for r in panel)
        for k in (
            "request",
            "informed",
            "either",
            "earlier",
            "prior",
            "verified",
            "added",
            "lost",
            "sources",
        )
    }
    assert (
        total["verified"]
        == total["prior"] + total["added"] - total["lost"]
        == sum(levels[k] for k in "GAW")
    )
    return dict(
        n=len(panel),
        projects=len({r["project"] for r in panel}),
        **total,
        levels={k: levels[k] for k in LEVELS},
        warnings=Counter(r["warning"] for r in panel),
        lost_ids=[r["number"] for r in panel if r["lost"]],
        added_ids=[r["number"] for r in panel if r["added"]],
    )


def run(write):
    cases = rows("before-question")
    sources = rows("directed-files")
    result = list(table(cases, sources, design(cases), read("before-support")))
    index = {r["number"]: r for r in result}
    groups = panels(cases)
    largest = Counter(r["project"] for r in cases).most_common(1)[0][0]
    assert largest == "sympy/sympy"
    groups["other_clear"] = [r for r in groups["clear"] if r["project"] != largest]
    groups["strict_time"] = [
        r for r in cases if r["answer_lag"] > 0 and r["answer"] != r["question"]
    ]
    groups["ordered"] = [r for r in cases if not r["disordered"] and not r["late_messages"]]
    for name in ("constraint", "reason", "contract"):
        groups[name + "_clear"] = [r for r in groups[name] if not r["leading"]]
        groups[name + "_outside"] = [r for r in groups[name] if r["project"] != largest]
    per_project = defaultdict(list)
    for r in result:
        per_project[r["project"]].append(r)
    stats = {k: summary([index[r["number"]] for r in panel]) for k, panel in groups.items()}
    report = dict(
        panels=stats,
        projects={p: summary(rs) for p, rs in per_project.items()},
        by_source=Counter(r["kind"] for r in sources),
        distinct_urls=len({r["url"] for r in sources}),
    )
    emit_table("directed", result, write)
    check("directed-results.json", json.dumps(report, sort_keys=True, indent=2) + "\n", write)
    for k in ("all", "clear", "other_projects", "reason", "constraint", "contract"):
        x = stats[k]
        print(k, x["n"], x["prior"], x["added"], x["lost_ids"], x["verified"], x["levels"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
