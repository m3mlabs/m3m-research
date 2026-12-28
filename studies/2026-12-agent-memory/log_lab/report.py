"""An offline report with linked observations. No external assets or network calls."""

import argparse
import csv
import json
import re
from functools import cache

from field_lab.archive import PRIVATE
from forward_lab.docstring import correct
from forward_lab.setup import request as assessment
from native_lab.bundle import encode, require

from . import attrs_results, field_packet, field_summary, measures
from .archive import LINKED
from .attrs_logs import CLARIFY, authors
from .constraints import labels
from .field import CONDUCT, TASKS
from .frame import OUT, ROOT, read
from .packets import participants
from .returns import judgments, key
from .window import read_calendar

REPORT = OUT / "logs.html"
TEMPLATE = ROOT / "templates/logs.html"
CAPTIONS = {
    3: "Jupyter cell magics",
    4: "Blank lines in stubs",
    5: "Spaces before fmt: skip",
    6: "Stable formatting flags",
    8: "AST comparisons",
    13: "Implicit command help",
    17: "POSIX pager selection",
    20: "Nested shell completion",
    21: "Plugin catalog spelling",
    36: "Converter annotations",
}


def sources():
    origins = read("frame")["rows"]
    info = read("constraints")["rows"]
    returns = {e["case"]: e for e in read("followup")["returns"]}
    calendar = {key(r): r for r in read_calendar()}
    rows = []
    for r, g, s, v in zip(origins, labels(), info, judgments(), strict=True):
        i = r["case"]
        require(i == s["case"] == g["case"] == int(v["case"]), "Origin mismatch")
        url = "https://github.com/" + r["repo"]
        ev = calendar.get(v["event"])
        later = returns.get(i, {})
        rows.append(
            dict(
                case=i,
                project=r["project"],
                title=r["title"],
                pr=r["pr"],
                url=url + "/pull/" + str(r["pr"]),
                date=r["merged"][:10],
                level=g["level"],
                claim=g["point"],
                check=g["check"],
                source=g["source"],
                urls=s["urls"],
                locations=s["locations"],
                grade=v["grade"],
                reason=v["reason"],
                event=ev["title"] if ev else "",
                later=url + "/commit/" + ev["commit"] if ev else "",
                request=v["request"],
                evidence=v["evidence"],
                parent=v["parent"],
                hours=later.get("hours"),
                distance=later.get("distance"),
                anchors=later.get("anchors", {}),
            )
        )
    return rows


def question(r):
    if "prompt" in r:
        return r["prompt"]
    i = r["case"]
    arm = r["arm"]
    if arm == "writer":
        return (
            assessment(r["snapshot"]["project"], "usual") + "\n\n[Dated public discussion linked below.]"
        )
    t = TASKS[i]
    body = t["request"] + (CLARIFY if arm == "clarify" else "") + " " + t["runtime"] + CONDUCT
    if arm.startswith("review-"):
        return (
            body
            + "\n\nPrior release assessment from the earlier adapter change\n\n"
            + authors()[arm[7:]]["answer"]
        )
    if arm in {"ranked", "original"}:
        idx = read("field-index")[str(i)]
        path = idx["original"] if arm == "original" else idx["ranking"][0]["path"]
        body += "\n\n[Public discussion supplied from " + path + ". See the linked PR.]"
    return body


def evidence(r, group, d, grade, review):
    i = r["case"]
    writer = r["arm"] == "writer"
    body = question(r)
    extra = set()
    if r["arm"] in LINKED or r["arm"] == "linked":
        if i == 20:
            extra = {m["id"] for m in r["initial"]} - click_prior()
        else:
            extra = {m["id"] for m in r["initial"] if m["reason"] == TASKS[i]["reason"]}
        require(len(extra) == 1, "Missing intervention")
    added = extra | {e["id"] for e in r["events"]}
    before = [m for m in r["initial"] if m["id"] in added]
    after = [m for m in r["after"] if m["id"] in added]
    initial = r["snapshot"]
    project = initial["project"]
    repo = {
        "pytest": "pytest-dev/pytest",
        "attrs": "python-attrs/attrs",
        "black": "psf/black",
        "click": "pallets/click",
    }[project]
    if i == 6:
        grade = dict(grade, tests=correct(grade["tests"], grade["calibration"]))
    if i == 36:
        dispatch = read("dispatch")
        grade = dict(grade, additional_dispatch=dispatch["origin" if writer else r["id"]])
    pr = None
    if writer:
        pr = initial["pr"]
    if group == "public" and r["arm"] in ("ranked", "original"):
        pr = int(re.search(r"worklog/pr-(\d+)/", body)[1])
    return dict(
        **d,
        panel=group,
        caption=CAPTIONS[i],
        question=body,
        answer=r["answer"],
        calls=r["tools"],
        denied=r["denials"],
        remarks=r["commentary"],
        events=r["events"],
        delta=r["delta"],
        initial=before,
        after=after,
        grade=grade,
        review=review,
        project=project,
        model_id=r["requested"],
        head=initial["head"],
        url=f"https://github.com/{repo}/tree/{initial['head']}",
        pr=f"https://github.com/{repo}/pull/{pr}" if pr else None,
    )


@cache
def click_prior():
    base = next(x for x in participants("discovery") if x["arm"] == "logs")
    return {m["id"] for m in base["initial"]}


def dataset(*, include_diagnostics=True):
    records = []
    reviews = {
        r["id"]: r for r in csv.DictReader((OUT / "logs-link-review.csv").read_text().splitlines())
    }
    registry = [
        ("capture", participants("capture")),
        ("discovery", participants("discovery")),
        ("ordinary", participants("ordinary")),
        ("public", field_packet.participants()),
    ]
    if include_diagnostics:
        registry.append(("diagnostics", attrs_results.participants()))
    for group, rows in registry:
        panel = {"public": "field", "diagnostics": "attrs"}.get(group, group)
        grades = read(panel + "-checks")
        if group == "capture":
            metrics = measures.capture(rows)
        elif group in ("discovery", "ordinary"):
            metrics = measures.discovery(rows, group)
        else:
            metrics = field_summary.measure(rows, grades)
        for r, d in zip(rows, metrics, strict=True):
            require(r["id"] == d["id"], "Joined wrong record")
            k = r["id"]
            records.append(evidence(r, group, d, grades.get(k, {}), reviews.get(k)))
    require(len(set(r["id"] for r in records)) == len(records), "Duplicate trial")
    data = dict(
        runs=records,
        sources=sources(),
        catalog=read("field-lookup")["21"],
        summary=read("summary"),
        reference=read("lifetime-reference"),
        checks=read("claim-checks"),
        landing=read("landing"),
        next_read=read("next-read"),
    )
    require(not PRIVATE.search(encode(data).decode()), "Sensitive entry")
    return data


def render(data):
    text = TEMPLATE.read_text()
    require(text.count("__EVIDENCE__") == 1, "Invalid report template")
    rows = json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    rows = rows.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026")
    return text.replace("__EVIDENCE__", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    data = dataset()
    html = render(data)
    if args.verify:
        require(html == REPORT.read_text(), "Changed report")
    else:
        REPORT.write_text(html)
    print(
        len(data["runs"]),
        "sessions",
        len(data["sources"]),
        "historical changes",
        len(html.encode()),
        "bytes",
    )
