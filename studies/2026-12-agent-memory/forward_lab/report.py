"""Offline report components for tracing a decision across two independent sessions."""

import argparse
import json
from pathlib import Path

from native_lab.bundle import require

from .analysis import build, decoded, windows
from .archive import OUT, code, load
from .articulation import FACTS
from .findings import FINDINGS
from .metrics import csv_text, tools
from .ordinary import evidence
from .reference import CHOICES
from .setup import ROOT, diff, sample

TEMPLATE = ROOT / "templates/forward.html"


def session(r):
    traced = []
    for t, m in zip(r["tools"], tools(r), strict=True):
        item = {k: t[k] for k in ("tool", "action", "result", "hook", "error")}
        item["flags"] = [
            k for k in ("search", "history", "query", "write", "hook", "truncated", "error") if m[k]
        ]
        traced.append(item)
    saved = {
        k: r.get(k)
        for k in (
            "answer",
            "prompt",
            "opening",
            "input",
            "cache_read",
            "cache_write",
            "output",
            "followups",
            "model",
            "warnings",
            "denials",
            "exception",
        )
    }
    return dict(
        **saved, tools=traced, writes=sum(e["write"] for e in tools(r)), logged=len(r.get("events", []))
    )


def content(r, ratings, probes):
    notes = []
    for n in diff(r["initial"], r["after"]):
        k = code(r, n)
        notes.append(dict(**n, rating=ratings.get(k), probe=probes.get(k)))
    if r["arm"] == "checked":
        return dict(notes=notes, run=None, explanation=CHOICES[r["case"]]["abstained"])
    if r["events"]:
        status = "The store changed but no new explanation remained."
    elif any(x["write"] for x in tools(r)):
        status = "A visible command mentioned a write. No change persisted in the store."
    else:
        status = "The agent finished the assessment without leaving a new record."
    return dict(notes=notes, run=session(r), explanation=status)


def observations(rows, mapping, ratings, probes):
    table = {(r["case"], r["arm"]): r for r in rows}
    records = []
    for i in sample():
        home = table[i, "usual"]
        s = home["snapshot"]
        outcome = mapping[i]
        writers = {key: content(table[i, key], ratings, probes) for key in ("usual", "asked", "checked")}
        records.append(
            dict(
                case=i,
                title=s["title"],
                project=s["project"],
                date=s["date"],
                commit=s["commit"],
                production=s["production"],
                scope=CHOICES[i]["scope"],
                prior=home["initial"],
                writers=writers,
                **outcome,
            )
        )
    return records


def render(data, template=TEMPLATE):
    raw = template.read_text()
    require(raw.count("__DATA__") == 1, "Invalid template")
    encoded = json.dumps(data, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    encoded = encoded.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    require("</" not in encoded, "Unsafe script payload")
    return raw.replace("__DATA__", encoded)


def replay(s, secondary, shipped, mechanism, regressions, branch):
    r = s.row
    exposure = "None added"
    if s.notes:
        visible = sum(e["first"] is not None for e in s.returns)
        if not visible:
            exposure = "Partial only" if any(e["fragments"] for e in s.returns) else "Unobserved"
        elif s.task["kind"] == "static":
            exposure = "Returned"
        elif any(e["timing"] == "before" for e in s.returns):
            exposure = "Before edit"
        else:
            exposure = "Same batch" if any(e["timing"] == "same batch" for e in s.returns) else "Late"
        if len(s.notes) > 1:
            exposure += f" · {visible}/{len(s.notes)}"
    extra = secondary.get(str(r["case"]), {}).get(r["id"])
    require((r["case"] in (4, 8, 20)) == (extra is not None), "Missing supplementary probe")
    sample = shipped.get(str(r["case"]), {}).get("proposals", {}).get(r["id"])
    require(
        (s.task["kind"] == "code" and r["case"] != 17) == (sample is not None), "Missing merged examples"
    )
    swapped = mechanism.get(r["id"])
    require((r["case"] == 20) == bool(swapped), "Missing code counterfactual")
    if swapped:
        require(
            [swapped["submitted"][key] for key in ("nested", "chained", "cleanup")]
            == [test["ok"] for test in s.marks["tests"][:3]],
            "Behavioral disagreement",
        )
    short = s.short()
    return dict(
        **session(r),
        arm=r["arm"],
        repeat=r["repeat"],
        grade=s.marks,
        delta=r["delta"],
        returns=s.returns,
        exposure=exposure,
        search=s.stats["search"],
        query=s.stats["query"],
        id=r["id"],
        order=r["order"],
        extra=extra,
        notes=s.notes,
        bothBranches=short["both_branches"],
        clues=evidence(r, short["first_edit"]),
        edit=short["first_edit"],
        shipped=sample,
        mechanism=swapped,
        protections=regressions.get(r["id"]),
        branch=branch.get(r["id"]),
    )


def interface(data, out=OUT):
    secondary = decoded(out, "secondary")
    shipped = decoded(out, "shipped")
    mechanism = decoded(out, "mechanism")
    regressions = decoded(out, "regressions")
    branch = decoded(out, "branch")
    require(set(regressions["proposals"]) == set(mechanism["submissions"]), "Missing test intervention")

    def session_card(session):
        return replay(
            session, secondary, shipped, mechanism["submissions"], regressions["proposals"], branch
        )

    cases = observations(
        data["writers"], data["matches"], data["ratings"], {r["id"]: r for r in data["probes"]}
    )
    more_index = windows(out, "later")[1]
    index = {c["case"]: c for c in cases}
    swapped = {(r["case"], r["model"]): r for r in data["both"]}
    choices = {(r["case"], r["model"]): r for r in data["abstained"]}
    activities = []
    for i, c in index.items():
        other = "sol" if c["writers"]["asked"]["run"]["model"] == "sonnet" else "sonnet"
        c["cross"] = content(swapped[i, other], {}, {})
        for decision in (c["cross"], c["writers"]["asked"]):
            decision["abstained"] = choices.get((i, decision["run"]["model"]))
        c["fact"] = FACTS.get(i)
        c["speech"] = [r for r in data["speech"] if r["case"] == i]
        c["events"] = data["counts"][i]
        additions = []
        for group in ("readers", "later"):
            additions.extend(s for s in data[group] if s.row["case"] == i)
        if not additions:
            continue
        t = additions[0].task
        extended = i in (20, 28)
        if extended:
            c["extended"] = t
            c["task"] = i
            rank = c["events"] + more_index[i, t["commit"]]
        else:
            rank = data["rank"][i, t["commit"]]
        elapsed = t["elapsed"] if extended else c["elapsed"]
        require(elapsed is not None and rank >= 1, "Missing task timing")
        group = [session_card(s) for s in additions]
        activities.append(
            dict(
                **t,
                days=round(elapsed / 86400, 2),
                rank=rank,
                extended=extended,
                runs=group,
                finding=FINDINGS[i],
            )
        )
    require(set(FINDINGS) == {t["case"] for t in activities}, "Missing description")
    return dict(
        cases=cases,
        tasks=activities,
        summary=data["report"],
        feature=20,
        historical=mechanism["historical"],
        timeline=regressions["timeline"],
        wording=[session_card(s) for s in data["wording"]],
    )


def files(out=OUT, history=False):
    if history:
        load(out, history=True)
    data, sheets = build(out, history)
    evidence = interface(data, out)
    yield "summary.json", json.dumps(data["report"], indent=2, sort_keys=True) + "\n"
    for name, rows in sheets.items():
        yield name + ".csv", csv_text(rows)
    yield "report.html", render(evidence)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify", action="store_true")
    parser.add_argument("--history", action="store_true")
    parser.add_argument("--results", type=Path, default=OUT)
    a = parser.parse_args()
    for name, body in files(a.results, a.history):
        file = a.results / ("forward.html" if name == "report.html" else "forward-" + name)
        if a.verify:
            require(file.read_bytes() == body.encode(), "Changed result " + name)
        else:
            file.write_text(body)
        print(file.name, len(body.encode()), "bytes")


if __name__ == "__main__":
    main()
