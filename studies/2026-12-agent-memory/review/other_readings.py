"""Measure alternative witnesses to a decision and follow the same claim.

Public checks bind references and labels to the frozen sampling frames. They
cannot certify the assessor's reading or independently verify private displays.
"""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

if __package__:
    from .other_claims import P, frame, sha, tsv
    from .portfolios import emit, encode, read
    from .prediction import csv_text
else:
    from other_claims import P, frame, sha, tsv
    from portfolios import emit, encode, read
    from prediction import csv_text

ROUTES = dict(
    patch="p",
    git="m",
    thread="t",
    other_git="a",
    other_thread="b",
    tree="f",
    change="pm",
    local="pmt",
    wide="pmtfab",
    tip="z",
)


def digest(s):
    assert re.fullmatch("[a-f0-9]{64}", s)


def check(x, a, b, c, events, history):
    # The archive ranks over eligible messages before sampling a passage.
    # The first-parent position is authoritative even if clocks disagree.
    assert a["n"] == b["n"] == c["n"] == x["n"]
    assert a["claim"] == b["claim"] == x["target"] and not b["files"]
    assert len(a["files"]) == len(set(a["files"]))
    assert set(a["groups"]) == set("opabf" + ("mt" if x["task"] else ""))
    assert set(b["groups"]) == set("lz")
    all_events = {
        e["event"]
        for e in events
        if e["task"] != x["task"]
        and e["at"] <= x["cut"]
        and e["task"].rsplit("-", 1)[0].replace("__", "/") == x["project"]
    }
    pos = x["position"]
    assert x["tip"] == history[-1][0]
    previous = {rev for rev, at, *_ in history[:pos] if at <= x["cut"]}
    following = {rev for rev, *_ in history[pos + 1 :]}
    assert len(following) == x["later"]
    pools = dict(
        o={x["event"]},
        p={x["landing"]},
        m={x["landing"]},
        t=set(x["other"]),
        a=previous,
        b=all_events,
        l=following,
    )
    assert x["landing"] not in previous | following
    if x["task"]:
        assert x["event"] not in (pools["t"] | pools["b"])
        assert all(events[i - 1]["at"] <= x["cut"] for i in pools["t"])
    groups = {**a["groups"], **b["groups"]}
    index = {}
    for label, group in groups.items():
        view = group["view"]
        if label == "o":
            assert len(view) == 1
        if label in "abl":
            assert group["seen"] == len(pools[label]) >= group["hits"]
            assert len(view) == min(8, group["hits"]) == len({d["target"] for d in view})
            scores = [d["score"] for d in view]
            assert scores == sorted(scores, reverse=True) and all(v[0] > 0 for v in scores)
        if label in "fz":
            assert group["hits"] >= len(view) and group["files"] >= len(
                set(d["target"] for d in view)
            )
            assert (
                len(view) <= 8 and max(Counter(d["target"] for d in view).values(), default=0) <= 2
            )
        if label in "pmt":
            seen = sum(d["chars"] for d in view)
            assert seen <= min(15000, group["total"])
            assert len(view) <= group["sections"]
            if group["total"] <= 15000:
                assert seen == group["total"] and len(view) == group["sections"]
        for j, d in enumerate(view, 1):
            digest(d["digest"])
            assert 0 < d["begin"] <= d["end"]
            if label in pools:
                assert d["target"] in pools[label]
            else:
                assert d["begin"] <= d["center"] <= d["end"] <= d["begin"] + 4
            if label in "tb":
                assert events[d["target"] - 1]["kind"] == d["kind"]
            index[label + str(j)] = d
    assert len(groups["l"]["view"]) == len(c["changes"])
    for j, row in enumerate(c["changes"], 1):
        k = row["index"]
        revision = index["l" + str(j)]["target"]
        assert row["target"] == revision and history[k][:2] == [revision, row["at"]]
        assert k > pos and history[k - 1][0] == row["parent"]
        digest(row["paths"])
        digest(row["digest"])
        assert set(row["shared"]) <= set(a["files"])
        assert len(row["seen"]) <= 6 and row["seen"] == sorted(set(row["seen"]))
        assert all(0 < v <= row["lines"] for v in row["seen"])
        index["d" + str(j)] = dict(begin=1, end=row["lines"], target=revision)
    return groups, index


def refs(codes, allowed, index, x):
    if codes == "-":
        return []
    out = []
    for code in codes.split(","):
        m = re.fullmatch(r"([a-z])([1-9]\d*)\.([1-9]\d*)([A-Z])(\+?)(\*?)", code)
        assert m is not None
        channel, j, line, grade, support, copy = m.groups()
        assert channel in allowed
        if channel in "ld":
            assert grade in "BRC" and not support and not copy
        else:
            assert grade in "SHIYO"
            assert not support or x["reason"] != "-"
            assert grade != "Y" or support
        passage = index[channel + j]
        assert passage["begin"] <= int(line) <= passage["end"], (x["n"], code)
        out.append(
            dict(
                ref=code,
                route=channel,
                j=int(j),
                line=int(line),
                target=passage["target"],
                label=grade,
                why=bool(support),
                copy=bool(copy),
            )
        )
    return out


def observe(x, changes, group, notes, passages, start):
    flags = {}
    for key, letters in ROUTES.items():
        selections = [v for v in notes if v["route"] in letters]
        if key in ("local", "wide"):
            flags[key + "_noncopy_choice"] = int(
                any(v["label"] in "SI" and not v["copy"] for v in selections)
            )
            flags[key + "_noncopy_why"] = int(any(v["why"] and not v["copy"] for v in selections))
        flags[key + "_choice"] = int(any(v["label"] in "SI" for v in selections))
        flags[key + "_why"] = int(any(v["why"] for v in selections))
        if key in ("change", "local", "wide", "tip"):
            flags[key + "_stated"] = int(any(v["label"] == "S" for v in selections))
            flags[key + "_opposed"] = int(any(v["label"] == "O" for v in selections))
            flags[key + "_together"] = int(any(v["why"] and v["label"] in "SI" for v in selections))
    rows = []
    prev = x["position"]
    for r in passages:
        change = changes[r["j"] - 1]
        assert change["index"] > prev and r["target"] == change["target"]
        prev = change["index"]
        rows.append(
            dict(
                n=x["n"],
                project=x["project"],
                landing=x["landing"],
                return_ref=r["ref"],
                kind=r["label"],
                revision=r["target"],
                at=change["at"],
                positions=prev - x["position"],
                days=(change["at"] - start) // 86400,
                same_files=len(change["shared"]),
                full_patch=int(r["route"] == "d" and r["line"] not in change["seen"]),
            )
        )
    flags.update(
        any_later=int(x["later"] > 0),
        any_match=int(bool(changes)),
        later_match=group["l"]["hits"],
        changes=len(changes),
        any_return=int(bool(rows)),
        returns=len(rows),
        carries=int(any(r["kind"] == "C" for r in rows)),
        qualifies=int(any(r["kind"] == "B" for r in rows)),
        reverses=int(any(r["kind"] == "R" for r in rows)),
        first_days=rows[0]["days"] if rows else "",
        first_position=rows[0]["positions"] if rows else "",
    )
    return flags, rows


def displays(directory, records, labels):
    for step, receipt in zip(("landing", "later", "delta"), records):
        a, b = read(directory / step / (str(receipt["n"]) + ".jsonl"))
        assert a == receipt
        if step == "delta":
            assert len(a["changes"]) == len(b)
            for d, v in zip(a["changes"], b):
                assert d["digest"] == sha(json.dumps(v["body"]))
                assert d["paths"] == sha(json.dumps(v["filenames"]))
                assert d["seen"] == [row[0] for row in v["body"]]
            continue
        for label, g in a["groups"].items():
            for j, d in enumerate(g["view"], 1):
                body = b[label + str(j)]
                assert d["digest"] == sha(json.dumps(body))
                assert d["chars"] == len("\n".join(s for k, s in body))
                assert [body[0][0], body[-1][0]] == [d["begin"], d["end"]]
        for r in labels:
            route = r["route"]
            if route in a["groups"]:
                key = route + str(r["j"])
                assert r["line"] in [v[0] for v in b[key]]


def ledger(private=None):
    table, events, histories = frame()
    raw = [read(P / ("channel-" + label + ".jsonl")) for label in ("landing", "later", "changes")]
    rated = tsv("channel-landing.tsv")
    future = tsv("channel-returns.tsv")
    assert all(len(v) == len(table) for v in [*raw, rated, future])
    cases = []
    returns = []
    for x, a, b, c, first, second in zip(table, *raw, rated, future):
        n, result, duplicate, cites, note = first
        num, changes, final, after = second
        assert n == num == str(x["n"]) and note.endswith(".") and after.endswith(".")
        assert re.fullmatch("[DAIX][LOWUN][RB-]", result)
        history = histories[x["project"]]["events"]
        group, index = check(x, a, b, c, events, history)
        evidence = refs(cites, "pmtfab", index, x)
        tip = refs(final, "z", index, x)
        later = refs(changes, "ld", index, x)
        if private:
            displays(private / "questions" / "channels", [a, b, c], evidence + tip + later)
        start = history[x["position"]][1]
        flags, observations = observe(x, c["changes"], group, evidence + tip, later, start)
        returns.extend(observations)
        if duplicate != "-":
            y = next(y for y in table if y["n"] == int(duplicate))
            assert y["landing"] == x["landing"]
            assert (x["at"], x["event"], x["n"]) > (y["at"], y["event"], y["n"])
        direct = int(result[0] == "D" and x["both"])
        unique = int(direct and duplicate == "-")
        cases.append(
            dict(
                **{
                    k: x[k]
                    for k in (
                        "n",
                        "project",
                        "source",
                        "url",
                        "task",
                        "landing",
                        "at",
                        "event",
                        "position",
                        "cut",
                        "tip",
                        "later",
                        "grades",
                        "both",
                        "channel",
                        "again",
                        "code",
                        "claim",
                        "reason",
                    )
                },
                partial=x["partial"],
                decision=result[0],
                kind=x["code"][1],
                land=result[1],
                contest=result[2],
                duplicate=duplicate,
                direct=direct,
                unique=unique,
                main=int(unique and x["code"][1] == "S"),
                has_reason=int(x["reason"] != "-"),
                twice_reason=int(x["grades"] == "RR"),
                integrated=start,
                window_days=(history[-1][1] - start) // 86400,
                files=len(a["files"]),
                omitted_sections=sum(
                    d["sections"] - len(d["view"]) for d in group.values() if "sections" in d
                ),
                patch_cut=int(group["p"]["total"] > 15000),
                thread_cut=int(group.get("t", {}).get("total", 0) > 15000),
                witnesses=cites,
                assessment=note,
                later_cites=changes,
                tip_cites=final,
                returns_note=after,
                **flags,
            )
        )
    assert {r["n"]: int(r["duplicate"]) for r in cases if r["duplicate"] != "-"} == {
        1595: 94,
        1587: 1651,
        1860: 1651,
    }
    assert all(r["has_reason"] for r in cases if r["twice_reason"])
    return cases, returns


def count(rows):
    def total(k):
        return sum(r[k] for r in rows)

    group = dict(
        n=len(rows),
        history=len({r["landing"] for r in rows}),
        projects=Counter(r["project"] for r in rows),
        source=Counter(r["source"] for r in rows),
        outcome=Counter(r["land"] for r in rows),
        contest=Counter(r["contest"] for r in rows),
        kinds=Counter(r["kind"] for r in rows),
        **{
            k: total(k)
            for k in (
                "patch_cut",
                "thread_cut",
                "has_reason",
                "twice_reason",
                "any_later",
                "any_match",
                "changes",
                "any_return",
                "returns",
                "carries",
                "qualifies",
                "reverses",
            )
        },
        returns_touched=sum(bool(r["qualifies"] or r["reverses"]) for r in rows),
        first_90plus=sum(r["first_days"] != "" and r["first_days"] >= 90 for r in rows),
        window_90plus=sum(r["window_days"] >= 90 for r in rows),
        window_365plus=sum(r["window_days"] >= 365 for r in rows),
        before_merge=sum(r["at"] < r["integrated"] for r in rows),
    )
    for key in ROUTES:
        available = [r for r in rows if r["task"] or key not in ("thread", "git")]

        def profile(case, mode=key):
            if not case["has_reason"]:
                return ""
            return str(case[mode + "_choice"]) + str(case[mode + "_why"])

        group[key] = dict(
            eligible=len(available),
            choice=sum(r[key + "_choice"] for r in available),
            why=sum(r[key + "_why"] for r in available),
            paired=Counter(profile(r) for r in available if r["has_reason"]),
            agreed=Counter(profile(r) for r in available if r["twice_reason"]),
        )
        for suffix in ("stated", "opposed", "together", "noncopy_choice", "noncopy_why"):
            field = key + "_" + suffix
            if rows and field in rows[0]:
                group[key][suffix] = total(field)
    return group


def summary(cases):
    unique = [r for r in cases if r["unique"]]
    main = [r for r in cases if r["main"]]
    largest = Counter(r["project"] for r in main).most_common(1)[0][0]
    sets = dict(
        all=cases,
        repeated=[r for r in cases if r["both"]],
        direct_all=[r for r in cases if r["direct"]],
        unique=unique,
        imported=[r for r in cases if r["decision"] == "I"],
        ambiguous=[r for r in cases if r["decision"] == "A"],
        procedure=[r for r in unique if r["kind"] == "P"],
        external=[r for r in unique if r["kind"] == "E"],
        all_project=[r for r in cases if r["direct"] and r["kind"] == "S"],
        main=main,
        omitting=[r for r in main if r["project"] != largest],
        confirmed=[r for r in main if r["land"] == "L"],
        agreed=[r for r in main if r["twice_reason"]],
        uncertain=[r for r in main if r["has_reason"] and not r["twice_reason"]],
        returned=[r for r in main if r["any_return"]],
        no_cut=[r for r in main if not r["omitted_sections"]],
        intact=[r for r in main if not r["partial"]],
    )
    for name in ("unique", "main", "omitting", "confirmed", "agreed", "returned"):
        for source in ("conversation", "git"):
            sets[name + "_" + source] = [r for r in sets[name] if r["source"] == source]
    return dict(largest=largest, **{k: count(v) for k, v in sets.items()})


def main(write, private):
    cases, returns = ledger(private)
    output = summary(cases)
    emit(P / "channel-choices.csv", csv_text(cases), write)
    emit(P / "channel-follow.csv", csv_text(returns), write)
    emit(P / "channel-witnesses.json", encode(output), write)
    print("Largest project", output["largest"])
    for group in ("unique", "main", "omitting", "confirmed", "main_conversation", "main_git"):
        d = output[group]
        print(
            group,
            d["n"],
            d["has_reason"],
            d["twice_reason"],
            d["outcome"],
            d["wide"]["paired"],
            d["any_return"],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--private", type=Path)
    args = parser.parse_args()
    main(args.write, args.private)
