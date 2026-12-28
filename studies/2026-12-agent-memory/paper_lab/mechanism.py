"""Link signed field changes to fixed evidence classes. Causal contrasts always include nondelivery."""

import argparse
from collections import Counter
from statistics import mean

from .effects import DEST, bundle, lines_of, observed, write_summary
from .native_results import ARCHIVE, FRAME, MEM, read
from .score import table
from .statistics import estimate

QUESTIONS = ("A1", "A2", "B")


def place(approval):
    if not approval["available"]:
        assert approval["tier"] == "handover" and not approval["search"]
        return "expired"
    if approval["search"]:
        assert approval["tier"] == "live"
        return "ticket"
    return {"live": "missed", "legacy": "desk", "handover": "agreement"}[approval["tier"]]


def state(field):
    if field["correct"] == "1":
        return "correct"
    if field["observed"] and field["observed"] == field["old"] and field["revised"] == "1":
        return "superseded"
    assert not field["observed"]
    return "other"


def describe(record, field):
    routes = set(filter(None, field["recent"].split("|")))
    first = set(filter(None, field["first"].split("|")))
    earlier = set(filter(None, field["prior"].split("|")))
    mark = int(record["timed"])
    opaque = bool(
        int(record["truncated"])
        or (not mark and (int(record["submitted"]) or record["first_edit"]))
    )
    assert first <= routes and bool(first) == bool(routes)
    assert routes <= MEM | ARCHIVE
    assert not routes or int(field["observed_latest"])
    return dict(
        correctness=int(field["correct"]),
        state=state(field),
        early=int(bool(routes)),
        before_or_unknown=int(bool(routes or opaque)),
        any_time=int(field["observed_latest"]),
        prior_early=int(bool(earlier)),
        prior_memory=int(bool(earlier & MEM)),
        prior_archive=int(bool(earlier & ARCHIVE)),
        prior_exclusive=int(bool(earlier) and not routes),
        first=field["first"] or "none",
        archive=int(bool(routes & ARCHIVE)),
        memory=int(bool(routes & MEM)),
        shared=int(bool(routes & ARCHIVE) and bool(routes & MEM)),
        auto_after_search=int("search_hook" in routes),
        auto_other=int("read_hook" in routes),
        explicit=int("explicit" in routes),
        search=int("search" in routes),
        read=int("read" in routes),
        search_or_trigger=int(bool(routes & {"search_hook", "search"})),
        memory_only=int(bool(routes & MEM) and not (routes & ARCHIVE)),
        archive_only=int(bool(routes & ARCHIVE) and not (routes & MEM)),
        memory_no_search=int(bool(routes & MEM) and not int(record["shell_or_tool_search"])),
        simultaneous=int(bool(first & MEM) and bool(first & ARCHIVE)),
        accepted_old=int(state(field) == "superseded"),
        search_calls=int(record["shell_or_tool_search"]),
        memory_queries=int(record["explicit"]),
    )


def cases(index, schedule):
    assert len(schedule) == 1152
    for k, c in FRAME.items():
        refs = index[k, "current"]
        for control in ("archive", "old"):
            if control not in c["arms"]:
                continue
            ref = index[k, control]
            question = "B" if control == "old" else "A2" if c["lapse"] else "A1"
            for f, g in zip(refs["fields"], ref["fields"], strict=True):
                assert f["name"] == g["name"] and f["order"] == g["order"]
                slot = place(schedule[k, f["name"]])
                changed = f["revised"] == "1"
                primary = (
                    question == "A1"
                    or (question == "A2" and slot == "expired")
                    or (question == "B" and changed)
                )
                a = describe(refs["info"], f)
                b = describe(ref["info"], g)
                if slot == "ticket":
                    assert a["first"] == b["first"] == "prompt"
                delta = a["correctness"] - b["correctness"]
                outcome = (
                    "gain"
                    if delta == 1
                    else "loss"
                    if delta == -1
                    else "both_right"
                    if a["correctness"]
                    else "both_wrong"
                )
                timing = (
                    "both"
                    if a["early"] and b["early"]
                    else "treated"
                    if a["early"]
                    else "untreated"
                    if b["early"]
                    else "neither"
                )
                yield dict(
                    id=k,
                    question=question,
                    domain=c["domain"],
                    model=refs["info"]["model"],
                    control=control,
                    lapse=int(c["lapse"]),
                    name=f["name"],
                    order=f["order"],
                    slot=slot,
                    revised=int(changed),
                    primary=int(primary),
                    transition=b["state"] + "-to-" + a["state"],
                    change=outcome,
                    timing=timing,
                    **{"t_" + key: value for key, value in a.items()},
                    **{"c_" + key: value for key, value in b.items()},
                )


def closure(group, k):
    return mean(r["t_" + k] for r in group), mean(r["c_" + k] for r in group)


def summary(rows):
    groups = bundle(rows, lambda r: r["id"])
    n = len(groups)
    counts = Counter(r["change"] for r in rows)
    result = dict(
        n=n,
        decisions=len(rows),
        transitions=dict(Counter(r["transition"] for r in rows)),
        change=dict(counts),
        timing={
            name: dict(Counter(r["timing"] for r in entrants))
            for name, entrants in bundle(rows, lambda r: r["change"]).items()
        },
    )
    for prefix in ["t_", "c_"]:
        result[prefix[0]] = dict(
            first=dict(Counter(r[prefix + "first"] for r in rows)),
            **{
                s[2:]: sum(r[s] for r in rows)
                for s, v in rows[0].items()
                if s.startswith(prefix)
                and isinstance(v, int)
                and s[2:] not in ("search_calls", "memory_queries")
            },
        )
    if n >= 2:
        metrics = {}
        for field in [
            "correctness",
            "early",
            "memory",
            "archive",
            "any_time",
            "prior_memory",
            "prior_exclusive",
            "accepted_old",
        ]:
            pairs = [closure(rs, field) for rs in groups.values()]
            metrics[field] = observed(pairs)
        for field in ["search_calls", "memory_queries"]:
            p = [closure(rs, field) for rs in groups.values()]
            metrics[field] = dict(
                treatment=mean(a for a, b in p),
                comparator=mean(b for a, b in p),
                **estimate([a - b for a, b in p], bounded=False),
            )
        bounds = [(closure(v, "early"), closure(v, "before_or_unknown")) for v in groups.values()]
        metrics["timing_limits"] = dict(
            lower=mean(t - d for (t, c), (u, d) in bounds),
            upper=mean(u - c for (t, c), (u, d) in bounds),
        )
        assert (
            metrics["timing_limits"]["lower"] - 1e-8
            <= metrics["early"]["mean"]
            <= metrics["timing_limits"]["upper"] + 1e-8
        )
        result["pairs"] = metrics
    return result


def partitions(rows):
    for question, group in bundle(rows, lambda r: r["question"]).items():
        core = [r for r in group if r["primary"]]
        yield question, core
        for k, part in bundle(core, lambda r: r["model"]).items():
            yield question + "/" + k, part
        for slot, part in bundle(group, lambda r: (r["slot"], r["lapse"])).items():
            yield question + "/all/" + ("lapsed" if slot[1] else "full") + "/" + slot[0], part
        if question == "A1":
            yield "A1/off_ticket", [r for r in core if r["slot"] != "ticket"]
        if question == "A2":
            yield "A2/full_job", group
            yield "A2/retained", [r for r in group if r["slot"] != "expired"]
        if question == "B":
            yield "B/retained", [r for r in core if r["slot"] != "expired"]
            yield "B/full", [r for r in core if not r["lapse"]]
            yield "B/expired", [r for r in core if r["slot"] == "expired"]
            yield "B/unchanged", [r for r in group if not r["revised"]]


def run():
    _, _, index = read("")
    scheduled = {(s["id"], s["field"]): s for s in lines_of("joined")}
    values = list(cases(index, scheduled))
    result = {tag: summary(entries) for tag, entries in partitions(values)}
    assert len(values) == 1728
    assert [result[v]["decisions"] for v in QUESTIONS] == [768, 128, 288]
    assert result["A1/off_ticket"]["n"] == 128
    table(DEST / "pathways.csv", values)
    write_summary("pathways", result)
    print(len(result), "panels", len(values), "field comparisons")


def check():
    from .check_results import fixture
    from .policies import FIELDS

    sample = {}
    scheduled = {(s["id"], s["field"]): s for s in lines_of("joined")}
    for k, c in FRAME.items():
        for arm in c["arms"]:
            info, fields, *_ = fixture(c, arm)
            info.update(
                timed=1, truncated=0, submitted=1, explicit=0, first_edit=3, shell_or_tool_search=1
            )
            for j, d in enumerate(fields):
                d["name"] = FIELDS[c["domain"]][j].key
                d.update({f: str(v) for f, v in d.items()})
                if place(scheduled[k, d["name"]]) == "ticket":
                    d.update(first="prompt", recent="prompt")
                elif arm == "current":
                    d.update(first="search_hook", recent="search_hook|read")
                elif arm == "old":
                    d["prior"] = "read_hook"
                else:
                    info["truncated"] = 1
                d["observed_latest"] = int(bool(d["recent"]))
            sample[k, arm] = dict(info=info, fields=fields)
    groups = dict(partitions(list(cases(sample, scheduled))))
    assert len(groups["A2"]) == 128
    x = summary(groups["A1/off_ticket"])
    assert x["pairs"]["timing_limits"] == dict(lower=0.0, upper=1.0)
    assert x["t"]["auto_after_search"] == x["t"]["shared"] == x["decisions"]
    z = summary(groups["B"])
    assert z["transitions"] == {"superseded-to-correct": 288}
    print("Route attribution, truncation sensitivity and transition counts checked")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--check", action="store_true")
    check() if p.parse_args().check else run()
