"""Identify earlier mainline entries without using the later diff or any model outcome."""

import argparse
import datetime
import hashlib
import json
import re
from collections import Counter, defaultdict
from itertools import groupby
from pathlib import Path

YEAR_START = 1609459200
YEAR_STOP = 1767225600
WEEK = 7 * 86400
PAPER = Path(__file__).resolve().parents[1] / "paper"
MERGE = re.compile(r"^Merge pull request #([1-9]\d{0,9})\b", re.I)
END = re.compile(r"\(#([1-9]\d{0,9})\)\s*$")
SHA = re.compile(r"(?<![0-9a-z_])([0-9a-f]{7,40})(?![0-9a-z_])", re.I | re.ASCII)
UNDO = re.compile(r"\bThis reverts commit\s+$", re.I)
FULL = re.compile(r"(?<![a-z0-9.-])github\.com/([\w.-]+/[\w.-]+)/pull/([1-9]\d{0,9})\b", re.I)
TAG = re.compile(r"(?<![\w./#-])(?:([\w.-]+/[\w.-]+))?#([1-9]\d{0,9})\b")


def sha(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def title(msg):
    header = msg.partition("\n")[0]
    return [m for p in (MERGE, END) if (m := p.search(header))]


def numbers(project, msg):
    skip = {m.start(1) for m in title(msg)}
    for rx in (TAG, FULL):
        for m in rx.finditer(msg):
            if m.start(2) in skip:
                continue
            if m[1] and m[1].lower() != project:
                continue
            yield int(m[2]), "link" if rx is FULL else "qualified" if m[1] else "number"


def fragments(msg):
    for m in SHA.finditer(msg):
        value = m[1].lower()
        if len(value) < 40 and (value.isdigit() or value.isalpha()):
            continue
        yield value, bool(UNDO.search(msg[max(0, m.start() - 48) : m.start()]))


def test():
    m = "Merge pull request #11 from trunk (#45)\n#43 and owner/repo#98 and org/lib#43 https://github.com/owner/REPO/pull/11 https://github.com/Zoo/REPO/pull/12"
    assert [x[1] for x in title(m)] == ["11", "45"]
    assert list(numbers("owner/repo", m)) == [(43, "number"), (98, "qualified"), (11, "link")]
    assert not list(numbers("owner/repo", "Revert (#43)"))
    assert list(numbers("owner/repo", 'Revert "Thing (#52)" (#87)')) == [(52, "number")]
    assert not list(numbers("owner/repo", "http://sample.one/q#34\nrepo#4\na/b#7"))
    assert list(
        fragments("12345678 abcdefg abcdefab 9abcd1 This reverts commit 1234a89.\nABCDEF23456")
    ) == [("1234a89", True), ("abcdef23456", False)]
    assert datetime.datetime.fromtimestamp(YEAR_STOP, datetime.timezone.utc).year == 2026


def identify(project, events, first=YEAR_START, stop=YEAR_STOP):
    parents = defaultdict(list)
    pr = defaultdict(list)
    for i, (rev, when, owned, ids, nums) in enumerate(events):
        assert re.fullmatch("[0-9a-f]{40}", rev)
        assert owned == sorted(set(owned))
        target = first <= when < stop
        if not target:
            assert not ids and not nums
        links = {}

        def ref(j):
            if j not in links:
                commit, date, *_ = events[j]
                links[j] = dict(
                    project=project,
                    earlier=commit,
                    later=rev,
                    old_date=date,
                    date=when,
                    old_pos=j,
                    pos=i,
                    intervening=i - j - 1,
                    lag=when - date,
                    number=0,
                    styles=[],
                    shortest=0,
                    full=False,
                    revert=False,
                )
            return links[j]

        for frag, revert in ids:
            matches = [j for j in parents[frag[:7]] if events[j][0].startswith(frag)]
            assert len(matches) == 1
            d = ref(matches[0])
            d["shortest"] = min(d["shortest"] or 40, len(frag))
            d["full"] |= len(frag) == 40
            d["revert"] |= revert
        for num, style in nums:
            assert len(pr[num]) == 1 and style in ("number", "link", "qualified")
            d = ref(pr[num][0])
            d["number"] = num
            d["styles"].append(style)
        for _, v in sorted(links.items()):
            v["styles"] = " ".join(sorted(set(v["styles"])))
            yield v
        for n in owned:
            pr[n].append(i)
        parents[rev[:7]].append(i)


def take(pairs, limit=768):
    def choose(r):
        return sha("|".join(("reference", r["project"], r["later"], r["earlier"])))

    def order(r):
        return sha("|".join(("read", r["project"], r["later"])))

    opts = []
    for _, g in groupby(pairs, key=lambda r: (r["project"], r["later"])):
        possible = [r for r in g if r["lag"] >= WEEK]
        if possible:
            opts.append(min(possible, key=choose))
    return [dict(index=n, **r) for n, r in enumerate(sorted(opts, key=order)[:limit], 1)]


def info(pairs):
    sizes = Counter((r["project"], r["later"]) for r in pairs)
    return dict(
        pairs=len(pairs),
        projects=len(set(r["project"] for r in pairs)),
        sources=len(set((r["project"], r["earlier"]) for r in pairs)),
        later=len(sizes),
        hashes=sum(bool(r["shortest"]) for r in pairs),
        numbers=sum(bool(r["number"]) for r in pairs),
        full=sum(r["full"] for r in pairs),
        reverts=sum(r["revert"] for r in pairs),
        multiple=sum(j > 1 for j in sizes.values()),
        adjacent=sum(not r["intervening"] for r in pairs),
        lag_below_zero=sum(r["lag"] < 0 for r in pairs),
    )


def histories():
    path = PAPER / "citation-frame.jsonl"
    with path.open(encoding="utf-8") as f:
        for s in f:
            yield json.loads(s)


def build():
    test()
    inventory = json.loads((PAPER.parent / "replay_lab" / "mirrors.json").read_text())
    pins = {k.lower(): v["tip"] for k, v in inventory.items()}
    total = Counter()
    target = Counter()
    overview = []
    pairs = []
    for p in histories():
        project, events = p["project"], p["events"]
        assert pins.pop(project) == events[-1][0] == p["tip"]
        assert len(set(e[0] for e in events)) == len(events)
        total.update(c[0] for c in events)
        hits = [c[0] for c in events if YEAR_START <= c[1] < YEAR_STOP]
        target.update(hits)
        found = list(identify(project, events))
        pairs += found
        overview.append(
            dict(
                project=project,
                chain=len(events),
                period=len(hits),
                **info(found),
                lagged=info([r for r in found if r["lag"] >= WEEK])["later"],
            )
        )
    assert (
        not pins
        and len(overview) == 78
        and sum(total.values()) == 240651
        and sum(target.values()) == 93737
    )
    sample = take(pairs)
    with (PAPER / "citation-inputs.jsonl").open(encoding="utf-8") as entries:
        inputs = [json.loads(s) for s in entries]
    assert len(inputs) == len(sample)
    for row, task in zip(inputs, sample):
        for k in ("old_body", "new_body"):
            assert re.fullmatch("[0-9a-f]{64}", row.pop(k))
        assert row == task
    assert len({(r["project"], r["later"]) for r in sample}) == len(sample)
    counts = dict(
        all=info(pairs),
        lagged=info([r for r in pairs if r["lag"] >= WEEK]),
        sample=info(sample),
        chain_unique=len(total),
        window_unique=len(target),
        crossovers=sum(v > 1 for v in total.values()),
        window_crossovers=sum(v > 1 for v in target.values()),
    )
    return overview, pairs, sample, counts


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true")
    args = parser.parse_args()
    project, pairs, sample, info_total = build()
    emit_table("citation-projects", project, args.write)
    emit_table("citation-links", pairs, args.write)
    emit_table("citation-sample", sample, args.write)
    check(
        "citation-counts.json", json.dumps(info_total, indent=2, sort_keys=True) + "\n", args.write
    )
    print(info_total)
