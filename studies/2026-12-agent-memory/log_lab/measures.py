"""Join observable delivery, voluntary behavior and independently graded outcomes."""

import argparse
import csv
from collections import Counter
from statistics import median

from field_lab.assess import normalize
from field_lab.history import digest
from forward_lab.analysis import traversal_read
from forward_lab.docstring import correct
from forward_lab.mechanism import PATH
from forward_lab.metrics import csv_text, first_source, returns_for, tools
from native_lab.bundle import encode, require

from .archive import ARMS, LINKED, MODELS
from .frame import OUT, emit, read
from .packets import participants
from .voluntary import behavior


def positions(items):
    return " ".join(str(n) for n in items)


def pre(row, k, edit):
    if k is None or not edit or k >= edit:
        return False
    if k == 0:
        return True
    batch = row["tools"][k - 1]["batch"]
    return not batch or batch != row["tools"][edit - 1]["batch"]


def common(row):
    b = behavior(row)
    tools_seen = list(tools(row))
    ambiguous = [
        n
        for n in b["write"]
        if "appears on 2 lines" in str(row["tools"][n - 1]["error"] or row["tools"][n - 1]["result"])
    ]
    return dict(
        **{
            k: row[k]
            for k in (
                "id",
                "model",
                "case",
                "arm",
                "order",
                "input",
                "cache_read",
                "cache_write",
                "output",
            )
        },
        tools=len(tools_seen),
        search=positions(t["position"] for t in tools_seen if t["search"]),
        history=positions(t["position"] for t in tools_seen if t["history"]),
        truncated=positions(t["position"] for t in tools_seen if t["truncated"]),
        **{k: positions(b[k]) for k in ("query", "skill", "write", "added", "changed", "removed")},
        ambiguous=positions(ambiguous),
        reopened=row["reopened"],
        patch=digest(encode(row["changes"])),
    )


def capture(rows):
    grades = read("capture-checks")
    landed = read("landing")
    reviewed = list(csv.DictReader((OUT / "logs-link-review.csv").read_text().splitlines()))
    notes = {n["id"]: n for n in reviewed}
    require(len(notes) == len(reviewed) and set(notes) == set(landed), "Link review mismatch")
    require({r["id"] for r in rows} == grades.keys(), "Missing implementation grade")
    result = []
    for r in rows:
        k = r["id"]
        b = common(r)
        g = grades[k]
        tests = correct(g["tests"], g["calibration"]) if r["case"] == 6 else g["tests"]
        require(
            bool(b["added"]) == (k in notes) and not b["changed"] and not b["removed"], "Note mismatch"
        )
        note = next((n for n in r["after"] if n["id"] == b["added"]), None)
        credit = notes.get(k, {})
        verdict = {s: all(t["ok"] for t in tests if t["group"] == s) for s in ("task", "boundary")}
        own = all(z["exit"] == 0 for z in g["own"])
        if not own:
            require(k == read("claim-checks")["stream_copy"]["id"], "Check environment")
        result.append(
            dict(
                **b,
                **verdict,
                own=own,
                all_checks=all(t["ok"] for t in tests),
                anchors=len(note["spans"]) if note else 0,
                **{key: credit.get(key, "") for key in ("truth", "information", "coverage", "check")},
            )
        )
    return result


def observed(r):
    # The archival review appears in plain file reads/search, even in a
    # compound command also running m3m. Exclude the m3m-only echo of it.
    for n, t in enumerate(r["tools"], 1):
        if t["tool"] not in ("Read", "Grep", "Bash"):
            continue
        action = t["action"]
        plain = "m3m " not in action or "worklog/0ef55fda47bb/review.txt" in action and "sed " in action
        raw = normalize(t["result"]).lower()
        if plain and (
            "chained group completion can stop" in raw
            or "verify nested and chained command completion" in raw
        ):
            yield n


def linked(row, note, edit):
    d = returns_for(row, note, edit)
    event = [e for e in row["events"] if e["id"] == note["id"]]
    next_note = next((m for m in row["after"] if m["id"] == note["id"]), None)
    return dict(
        via=d["via"],
        via_hook=positions(d["hook"]),
        via_query=positions(d["explicit"]),
        opening=d["opening"],
        search_hook=d["on_search"],
        timing=d["timing"],
        touched=bool(event),
        retained=bool(next_note),
        text_same=bool(next_note and next_note["reason"] == note["reason"]),
        drifted=bool(next_note and any(s["drifted"] for s in next_note["spans"])),
    )


def discovery(rows, panel="discovery"):
    data = read(panel + "-checks")
    require({r["id"] for r in rows} == data.keys(), "Missing verification")
    base = next((r for r in rows if r["arm"] == "logs"), rows[0])
    original = {n["id"] for n in base["initial"]}
    result = []
    for r in rows:
        edit = first_source(r, [PATH])
        require(edit, "Missing production edit")
        k = r["id"]
        g = data[k]
        c = g["control"]
        chain = c["submitted"]["chained"]
        require(c["toggled"] == dict(c["submitted"], chained=not chain), "Reversal mismatch")
        require(chain == g["tests"][1]["ok"], "Contradictory result")
        events = c["lifetime"]
        require(len(events) == 2 and events[0] == events[1], "Inspect different callback lifetimes")
        raw = list(observed(r))
        before = pre(r, min(raw, default=None), edit)
        delivery = {
            name: None
            for name in [
                "via",
                "via_hook",
                "via_query",
                "opening",
                "search_hook",
                "timing",
                "touched",
                "retained",
                "text_same",
                "drifted",
            ]
        }
        if r["arm"] in LINKED:
            (note,) = [n for n in r["initial"] if n["id"] not in original]
            delivery = linked(r, note, edit)
        p = dict(
            **common(r),
            repeat=r["repeat"],
            edit=edit,
            both_source=traversal_read(r, edit),
            raw=positions(raw),
            raw_prior=before,
            review_prompt=r["arm"] == "ranked",
            **delivery,
            **c["submitted"],
            suite=g["tests"][-1]["ok"],
            own=all(z["exit"] == 0 for z in g["own"]),
            callback=events[0] == ["callback", "child", "root"],
            detects=chain and any(t["failures"] for t in c["tests"]["alternate"]),
            source_patch=digest(encode(r["changes"][PATH])),
        )
        result.append(p)
    return result


def tally(rows, fields):
    return dict(n=len(rows), **{k: sum(bool(r[k]) for r in rows) for k in fields})


def usage(rows):
    return {
        k: median(r[k] for r in rows) for k in ["input", "cache_read", "cache_write", "output", "tools"]
    }


def summarize(cap, disc):
    landed = read("landing")
    links = [r for r in cap if r["anchors"]]
    known = [r for r in disc if r["via"]]
    result = dict(
        capture={
            model: tally(
                [r for r in cap if r["model"] == model],
                "task all_checks query skill write added ambiguous".split(),
            )
            for model in MODELS
        },
        notes={
            k: dict(Counter(r[k] for r in links)) for k in ("truth", "information", "coverage", "check")
        },
        anchors=sum(r["anchors"] for r in links),
        transfer={
            k: dict(
                visible=sum(v[k]["visible"] for v in landed.values()),
                hits=sum(sum(v[k]["hits"]) for v in landed.values()),
            )
            for k in ["branch", "committed", "merged", "landed", "next_branch"]
        },
        discovery={},
        delivery=dict(Counter(r["via"] for r in known)),
        introduced=tally(known, "touched retained text_same drifted search_hook".split()),
        before=sum(r["timing"] == "before" for r in known),
        variants={k: len({r[k] for r in disc}) for k in ("patch", "source_patch")},
    )
    for arm in ARMS:
        rows = [r for r in disc if r["arm"] == arm]
        result["discovery"][arm] = dict(
            **tally(
                rows,
                (
                    "nested chained cleanup suite own both_source raw raw_prior callback "
                    "detects query history search touched"
                ).split(),
            ),
            models={model: sum(r["chained"] for r in rows if r["model"] == model) for model in MODELS},
            median=usage(rows),
        )
    return result


def sheet(name, rows, verify):
    file = OUT / f"logs-{name}.csv"
    if verify:
        require(file.read_text() == csv_text(rows), "Changed " + name)
    else:
        file.write_text(csv_text(rows))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    p.add_argument("--ordinary", action="store_true")
    opts = p.parse_args()
    if opts.ordinary:
        rows = discovery(participants("ordinary"), "ordinary")
        sheet("ordinary", rows, opts.verify)
        result = tally(rows, "nested chained cleanup suite own callback detects added".split())
        result["median"] = usage(rows)
        result["by_client"] = {
            model: tally(
                [r for r in rows if r["model"] == model], "chained callback detects added".split()
            )
            for model in MODELS
        }
        emit("ordinary", result, opts.verify)
        print(result)
        return
    cap = capture(participants("capture"))
    disc = discovery(participants("discovery"))
    result = summarize(cap, disc)
    sheet("capture", cap, opts.verify)
    sheet("discovery", disc, opts.verify)
    emit("summary", result, opts.verify)
    print(result["capture"], result["delivery"], result["introduced"])
    for arm, x in result["discovery"].items():
        print(arm, *[x[k] for k in "chained raw raw_prior callback detects".split()], x["models"])


if __name__ == "__main__":
    main()
