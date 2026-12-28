"""Present derived outcomes and the assessed public handoff stimuli without client logs."""

import csv
import hashlib
import json
from pathlib import Path

from paper_lab.design import ROOT, plan
from paper_lab.history import account, signoff, versions
from paper_lab.policies import FIELDS
from review.available import ratings, ratings_by_id
from review.estimates import results as effect_index
from review.verify import cutoff

from . import (
    acceptance,
    advisor,
    authors,
    citations,
    dates,
    displays,
    handoffs,
    ratify,
    reports,
    reviews,
    revisions,
    tickets,
    walk,
)

D = ROOT / "paper"
S = {
    "A1": ("contracts", "fraction"),
    "A2": ("contracts", "expired"),
    "B": ("contracts", "revised"),
    "H1": ("handoff", "expired"),
    "H2": ("handoff", "revised"),
    "S": ("joined", "fraction"),
    "C": ("inline", "expired"),
}
MONEY = ("input", "read", "write", "output")
METRICS = ("n", "mean", "lower", "upper", "gained", "lost", "tied", "alpha")
PUBLIC = ("field", "strong", "local", "direct", "triage")


def read(name):
    with (D / (name + ".csv")).open() as f:
        return list(csv.DictReader(f))


def contents(name):
    return json.loads((D / (name + ".json")).read_text())


def lines(name):
    return [json.loads(s) for s in (D / (name + ".jsonl")).read_text().splitlines()]


def cases():
    initial = {r["id"]: r["hits"] for r in contents("controls")}
    out = {}
    for c in plan():
        k = c["id"]
        old, new = versions(c)
        fields = []
        for j, f in enumerate(FIELDS[c["domain"]]):
            path, _, ref, _ = signoff(c, j, 1)
            expired = bool(c["lapse"] and c["levels"][j] == "handover")
            fields.append(
                dict(
                    name=f.key,
                    label=f.meaning,
                    july=f.rules[old[j]],
                    now=f.rules[new[j]],
                    ref=ref,
                    tier=c["levels"][j],
                    expired=expired,
                    revised=old[j] != new[j],
                    prompt=path in initial[k],
                )
            )
        out[k] = dict(
            name=account(c)[0], identities=list(account(c)), domain=c["domain"], fields=fields
        )
    return out


def select(row, keys):
    return {k: row[k] for k in keys}


def funds(r):
    return [int(r[k]) for k in MONEY]


def identity(r):
    return r["id"], r["arm"]


def release_gate(r):
    return all(r[k] == r["repeat_" + k] == "1" for k in ("preview", "wire"))


def session(s, fields, answer):
    viewed = []
    for x in sorted(fields, key=lambda r: int(r["order"])):
        m = "right" if x["correct"] == "1" else "wrong" if x["observed"] != "" else "other"
        viewed.append(dict(result=m, current=x["recent"], july=x["prior"], seen=int(x["seen"])))
    assert len(viewed) == 6 and sum(d["result"] == "right" for d in viewed) == int(s["correct"])
    return dict(
        steps=int(s["tools"]),
        solved=int(s["resolved"]),
        fields=viewed,
        model=s["model"],
        tokens=funds(s),
        disclosure=answer["category"],
        trace=s["session_hash"],
        edit=int(s["submitted"]),
        calls=int(s["explicit"]),
        truncated=int(s["truncated"]),
    )


def operations(sessions):
    observations = {(identity(e), int(e["event"])): e for e in read("command-events")}
    for q in lines("delivery"):
        s = sessions[identity(q)]
        s["events"] = []
        for field, steps in zip(s["fields"], q["routes"], strict=True):
            field["steps"] = [
                [e["step"], e["route"], e["version"], int(e["before"])] for e in steps
            ]
    for x in read("evidence-events"):
        k, i = identity(x), int(x["event"])
        sequence = sessions[k]["events"]
        assert i == len(sequence) + 1
        observed = observations.get((k, i), {})
        codes = [
            int(x["search"]),
            x["manual"].replace("|", ", "),
            int(bool(x["prefix"]) or int(x["read"])),
            int(observed.get("source", 0)),
            int(x["clipped"]),
            int(x["failed"]),
            int(x["edit"]),
            int(observed.get("warning", 0)),
            int(x["early"]),
        ]
        sequence.append(codes)
    assert all(len(s["events"]) == s["steps"] for s in sessions.values())


def proposals(sessions):
    labels = {r["key"]: r for r in read("implementation-labels")}
    jobs = {identity(r): r for r in read("implementation-jobs")}
    receipts = {r["id"]: r for r in lines("revision-actions")}
    assert set(sessions) == set(jobs)
    seen = set()
    for slot in lines("implementation-inventory"):
        k = identity(slot)
        job = jobs[k]
        notes, retained = [], []
        july = receipts[slot["id"]] if slot["arm"] == "old" else None
        actions = {
            key: [event["mode"], event["event"]]
            for event in (july or {}).get("ack", [])
            for key in event["proposed"]
        }
        assert k not in seen
        seen.add(k)
        for m in slot["entries"]:
            if m["original"] is not None:
                retained.append(m["original"])
                continue
            label = labels[m["key"]]
            sites = []
            for s in m["sites"]:
                span = str(s["start"]) + ("-" + str(s["end"]) if s["end"] != s["start"] else "")
                suffix = " (unresolved)" if not s["resolved"] else ""
                sites.append(s["path"] + ":" + span + suffix)
            notes.append(
                dict(
                    index=int(label["index"]),
                    text=m["reason"],
                    sites=sites,
                    code=label["mask"],
                    why=label["reason"],
                    via=actions[m["key"]] if july else None,
                )
            )
        assert len(notes) == int(job["proposals"])
        sessions[k]["proposed"] = dict(
            kept=sorted(retained),
            start=slot["arm"],
            notes=sorted(notes, key=lambda n: n["index"]),
            passedWithOld=int(job["any_correct_after_revision"]),
            complete=int(job["all_rules"]),
            denied=july["denied"] if july else [],
        )
    assert seen == sessions.keys()


def load_native(panel):
    prefix = panel + "-" if panel != "contracts" else ""
    fields = {}
    for r in read(prefix + "decisions"):
        fields.setdefault(identity(r), []).append(r)
    answers = {identity(r): r for r in read(panel + "-answers")}
    sessions = {
        identity(r): session(r, fields[identity(r)], answers[identity(r)])
        for r in read(prefix + "sessions")
    }
    if panel == "contracts":
        operations(sessions)
        proposals(sessions)
        for r in read("original-checks"):
            sessions[identity(r)]["gate"] = release_gate(r)
        assert all("gate" in s for s in sessions.values())
    if panel == "inline":
        for event in lines("inline-delivery"):
            row = sessions[identity(event)]
            for e in event["exact"]:
                if e["before"]:
                    field = row["fields"][e["order"]]
                    label = "latestText" if e["version"] else "priorText"
                    field.setdefault(label, [])
                    if e["route"] not in field[label]:
                        field[label].append(e["route"])
    if panel == "handoff":
        for rec in read("handoff-seen"):
            field = sessions[rec["id"], rec["start"] + "_carry"]["fields"][int(rec["field"])]
            field["handed"] = rec["current_routes"]
            field["stale"] = rec["obsolete_routes"]
    scores = contents(panel + "-results")
    effects = read(panel + "-effects")
    out = {}
    for q, (target, measure) in S.items():
        if target != panel:
            continue
        result = (
            scores["scores"][measure] if panel == "inline" else scores["comparisons"][q]["primary"]
        )
        entries = []
        for r in effects:
            if r["question"] != q:
                continue
            k = r["id"]
            pair = [sessions.get((k, r[side])) for side in ("comparator", "treatment")]
            short = int(r["identical"])
            assert bool(short) == (pair == [None, None])
            row = dict(id=k, delta=float(r["delta"]), same=short, base=pair[0], test=pair[1])
            if not short:
                row["b"] = float(r["comparator_score"])
                row["a"] = float(r["treatment_score"])
                assert abs(row["a"] - row["b"] - row["delta"]) < 1e-7
            entries.append(row)
        assert len(entries) == result["n"]
        assert abs(sum(r["delta"] for r in entries) / len(entries) - result["mean"]) < 1e-7
        out[q] = dict(metric=measure, stats=select(result, METRICS), pairs=entries)
    return out


def public_data(panel):
    results = contents(panel + "-results")
    jobs = {}
    for row in read(panel + "-repairs"):
        item = dict(
            ok=int(row["resolved"]),
            both=int(row["double"]),
            state=row["status"],
            reuse=bool(row["reuse"]),
            patch=row["patch"],
            cost=funds(row),
        )
        if panel == "field":
            item.update(prior=int(row["eligible"]), delivered=int(row["before_count"]))
        jobs.setdefault(row["id"], {}).setdefault(row["arm"], []).append((int(row["copy"]), item))
    for job in jobs.values():
        for a, v in job.items():
            job[a] = [d for i, d in sorted(v)]
    if panel == "triage":
        scores = {
            k.replace("_minus_", "_vs_"): v["main"] for k, v in results["comparisons"].items()
        }
    else:
        scores = {k: v["resolved"] for k, v in results["questions"].items()}
    for stat in scores.values():
        assert stat["n"] == len(jobs)
    return dict(
        stats={k: select(v, METRICS + ("treatment", "comparator")) for k, v in scores.items()},
        jobs=jobs,
    )


def public_sources():
    evidence = {
        x["id"]: select(x, ("support", "transfer", "evidence", "interpretation"))
        for x in read("note-review")
    }
    hashes = {x["id"]: x["note_sha"] for x in read("note-review")}
    for x in lines("handoff-text"):
        assert x["note_sha"] == hashes[x["id"]] == hashlib.sha256(x["text"].encode()).hexdigest()
        evidence[x["id"]]["handoff"] = x["text"]
    assert all("handoff" in e for e in evidence.values())
    jobs = {x["id"]: x for x in contents("public")["cases"]}
    for r in read("windows"):
        k = r["id"]
        a = jobs[k]["attribution"]
        evidence[k].update(
            project=r["project"],
            window=int(r["applicable"]),
            age=float(r["linked_age_days"]),
            direct=int(r["directly_modified"]),
            source=a["rev"],
            name=a["name"],
            line=a["then"],
        )
    for r in lines("triage"):
        evidence[r["id"]]["thread"] = dict(
            n=r["count"], days=(r["opened"] - r["first"]) / 86400, link=r["urls"][0]
        )
    for r in read("opportunity"):
        evidence[r["id"]]["opportunity"] = select(r, ("point", "reason", "conveys", "comment"))
    for r in read("patch-pairs"):
        d = evidence[r["id"]].setdefault("change", {})
        d[r["comparison"]] = select(r, ("relation", "diagnosis", "failed"))
    for r in read("patch-tests") + read("interaction-tests"):
        if int(r["trial"]) == 1:
            evidence[r["id"]].setdefault("variants", []).append(
                select(r, ("arm", "variation", "resolved", "lost"))
            )
    chain_evidence(evidence)
    return evidence


def chain_evidence(evidence):
    def key(r):
        return r["id"], r["earlier"]

    ratings = {key(r): r for r in read("inspection-pairs") if int(r["field"])}
    reason = {key(r): r["reason"] for r in read("field-precision")}
    for j in read("field-chain-jobs"):
        evidence[j["id"]]["prior"] = []
    for r in read("field-chain"):
        k = key(r)
        a = ratings[k]
        trace = dict(
            prior=r["earlier"].split("-")[-1],
            support=r["support"],
            assessment=r["assessment"],
            precision=r["precision"],
            why=reason.get(k, ""),
            decision=a["interpretation"],
            written=int(r["written"]),
            full=int(r["prior_full"]),
            routes=[v for v in ("read_hook", "search_hook", "explicit") if int(r[v])],
        )
        evidence[r["id"]]["prior"].append(trace)
    for j in read("field-chain-jobs"):
        p = evidence[j["id"]]["prior"]
        assert len(p) == int(j["total"])
        assert sum(t["full"] for t in p if t["precision"]) == int(j["prior_full"])
        assert sum(t["full"] for t in p if t["precision"] == "states") == int(j["stated_full"])
        p.sort(key=lambda t: (-int(bool(t["precision"])), int(t["prior"])))


def followups(evidence):
    for r in read("replication-pairs"):
        evidence[r["id"]].setdefault("again", []).append(select(r, ("copy", "summary", "archive")))
    discussion(evidence)
    history_of_choice(evidence)
    search_sources(evidence)


def repeat_changes(evidence):
    """Label edits only within a job. The letter A can mean different code elsewhere."""
    results = contents("repeat-variation")
    scores = {}
    for r in read("repeat-variation"):
        terms = {}
        versions = []
        for n in range(1, 4):
            v = []
            for arm in ("archive", "summary"):
                word = r[arm + str(n)]
                if r["endpoint"] == "patch":
                    v.append(terms.setdefault(word, chr(65 + len(terms))) if word else "—")
                else:
                    v.append(int(word))
            versions.append(v)
        scores.setdefault(r["endpoint"], {})[r["id"]] = versions
    assert all(len(z) == 107 for z in scores.values())
    for k, observed in scores["resolved"].items():
        assert observed == [[int(r["archive"]), int(r["summary"])] for r in evidence[k]["again"]]
    seen = set()
    for r in read("repeat-cases"):
        k, i = r["id"], int(r["round"]) - 1
        a, b = scores["resolved"][k][i]
        assert b - a == int(r["delta"]) != 0 and (k, i) not in seen
        seen.add((k, i))
        case = select(r, ("assessment", "relation", "choice"))
        assert evidence[k].setdefault("caseStudy", case) == case
    assert len(seen) == 33 and len({k for k, _ in seen}) == 19
    return {
        k: dict(
            values=v,
            within=results[k]["within"],
            across=results[k]["across"],
            interval=results[k]["interval"],
        )
        for k, v in scores.items()
    }


def search_sources(evidence):
    reasons = {(r["number"], r["group"], r["search"]): r for r in ratings("precedent-judgments")}
    cards = ratings_by_id()
    for k, card in cards.items():
        assert len(evidence[k]["thread"]["choices"]) == 4
        evidence[k]["thread"]["precedents"] = card
        card.update(older={}, contrary=False, prior=False)
    for r in read("precedent-evidence"):
        item = cards[r["id"]]
        why = reasons[r["number"], r["group"], r["search"]]
        assert r["support"] == why["support"] and item["number"] == r["number"]
        item["contrary"] |= r["support"] == "I" or bool(int(r["competing"]))
        item["prior"] |= r["support"] == "D"
        item["older"].setdefault(r["group"], {})[r["search"]] = dict(
            label=r["support"],
            why=why["reason"],
            position=int(r["position"]),
            competing=bool(int(r["competing"])),
            rank=int(r["rank"] or 0),
            documents=int(r["documents"]),
            windows=int(r["windows"]),
        )
    for c in cards.values():
        assert len(c["older"]) == 4 and all(len(v) == 2 for v in c["older"].values())
        c["added"] = c["handoff"] == "D" and c["request"] != "D" and not c["prior"]
    assert sum(x["added"] for x in cards.values()) == 14
    assert sum(x["contrary"] for x in cards.values()) == 4


def history_of_choice(evidence):
    """Keep applications of a test separate from deliberate removals of old code."""
    edits = {}
    for r in lines("after-inputs"):
        if r["panel"] != "reference" and r["grade"]:
            assert r["variant"]
            edits.setdefault(r["id"], set()).add(r["variant"])
    prior = {r["id"]: r["variant"] for r in lines("after-inputs") if r["panel"] == "reference"}
    runs = {
        (r["id"], r["number"], r["variant"]): all(q["status"] == "pass" for q in r["runs"])
        for r in lines("after-variants")
    }
    detection = {(r["number"], r["id"]): r for r in read("after-detection")}
    routes = {}
    for info in read("test-routing") + read("test-catalog"):
        if not int(info["undo"]):
            continue
        key = (info["undo"], info["id"])
        entries = routes.setdefault(key, {})
        assert info["policy"] not in entries
        entries[info["policy"]] = [
            int(info[q])
            for q in (
                "changes",
                "files",
                "functions",
                "selectors",
                "target_file",
                "target_function",
                "target_index",
            )
        ]
    assert len(routes) == 216
    for r in read("after-pairs"):
        k, n = r["id"], r["number"]
        t = evidence[r["earlier"]]["thread"]
        assert n == t["number"] and t["choices"]
        d = detection.pop((n, k))
        assert all(r[f] == d[f] for f in ("before", "result", "undo", "gate", "file", "exact"))
        tested = []
        if r["before"] == "pass":
            tested = [
                r["result"] == "pass" if v == prior[k] else runs[k, int(n), v]
                for v in edits.get(k, ())
            ]
        t.setdefault("later", []).append(
            dict(
                pr=k.split("-")[-1],
                base=r["base"],
                days=int(r["seconds"]) // 86400,
                sec=int(r["seconds"]),
                commits=int(r["intervening"]),
                overlap=(r["gap"] if int(r["observed"]) and r["before"] == "pass" else None),
                shared=int(r["shared"]),
                passed=sum(tested),
                edit_count=len(tested),
                route=routes.pop((n, k)) if d["altered"] else None,
                **select(d, ("before", "result", "undo", "gate", "control", "altered")),
            )
        )
    assert not detection and not routes
    traced = {
        k: v["thread"]["later"] for k, v in evidence.items() if v.get("thread", {}).get("later")
    }
    assert len(traced) == 24 and sum(map(len, traced.values())) == 440
    for items in traced.values():
        items.sort(key=lambda r: (r["sec"], r["pr"]))


def discussion(evidence):
    """Prefer the original submissions to all after-the-fact changes."""
    for r in read("triage-writers"):
        t = evidence[r["id"]]["thread"]
        t.update(author=funds(r), length=int(r["source_tokens"]), size=int(r["memo_tokens"]))
    for r in read("thread-judgments"):
        evidence[r["id"]]["thread"].update(
            select(
                r,
                (
                    "class_",
                    "target_ref",
                    "agreement",
                    "proposal",
                    "number",
                    "point",
                    "check",
                    "check_reason",
                    "note",
                    "note_reason",
                    "unsupported",
                    "citation",
                    "skipped",
                ),
            )
        )
    hashes = {r["id"]: r["digest"] for r in lines("thread-notes")}
    shared = lines("thread-text")
    assert len(shared) == len(hashes) == 114
    for r in shared:
        assert r["hash"] == hashes[r["id"]]
        if r["text"]:
            assert hashlib.sha256(r["text"].encode()).hexdigest() == r["hash"]
        evidence[r["id"]]["thread"].update(select(r, ("text", "omitted")))
    for r in read("choices-study"):
        t = evidence[r["id"]]["thread"]
        if r["number"] == "38":
            continue
        assert t["check"] == "required" and t["class_"] == "choice"
        assert r["trial1"] == r["trial2"] and r["check1"] == r["check2"]
        t["selector"] = r["selector"]
        t.setdefault("choices", {})[r["side"]] = select(r, ("trial1", "check1", "resolved"))
    for r in read("thread-splits"):
        t = evidence[r["id"]]["thread"]
        assert t.setdefault("split", r["reason"]) == r["reason"]
        t.setdefault("pairs", []).append(select(r, ("winner", "loser", "relation")))
    for row in lines("triage-tests"):
        t = evidence[row["id"]]["thread"]
        records = row["tests"]
        if row["variation"] == "inspect":
            assert len(records) == 1 and records[0]["matches"] == 1
            t.setdefault("inspect", {})[row["side"]] = [
                name + ":" + str(n) for name, n in records[0]["sites"].values()
            ]
            continue
        assert len(records) == 2 and records[0] == records[1]
        assert row["focus"].get("trial1") == row["focus"].get("trial2")
        t.setdefault("variations", []).append(
            dict(
                side=row["side"],
                action=row["variation"],
                passed=records[0]["resolved"],
                original=row["original"],
                probe=row["focus"].get("trial1", ""),
                changes=[[k.rsplit("::", 1)[-1], x, y] for k, x, y in records[0]["changed"]],
            )
        )
    selected = [e["thread"] for e in evidence.values() if "thread" in e]
    assert len(selected) == 114 and sum(len(t.get("choices", {})) for t in selected) == 96
    assert sum(len(t.get("variations", [])) for t in selected) == 23
    assert sum(len(t.get("pairs", [])) for t in selected) == 50
    assert sum(len(t.get("inspect", {})) for t in selected) == 6
    opening(evidence, "triage")


def opening(evidence, panel):
    groups = {}
    name = "opening-" + panel
    for r in read(name + "-edits"):
        if r["change"]:
            continue
        g = groups.setdefault(
            r["id"],
            dict(
                n=int(r["tested"]),
                overlap=int(r["same"]),
                strict=int(r["strict"]),
                reference=r["reference"],
                results={},
            ),
        )
        assert g["n"] == int(r["tested"])
        g["results"][r["arm"]] = dict(
            status=r["earlier"],
            passing=int(r["held"]) if r["held"] else None,
            failed=int(r["failed"]) if r["failed"] else None,
            success=int(r["resolved"]),
        )
    for r in read(name + "-pairs"):
        if r["contrast"] != "diagnostic":
            groups[r["id"]].setdefault("pairs", {})[r["contrast"]] = r["resolved"]
    assert len(groups) == 114 and sum(g["strict"] for g in groups.values()) == 98
    for k, g in groups.items():
        assert len(g["pairs"]) == len(g["results"]) == 3
        evidence[k]["thread"].setdefault("opening", {})[panel] = g


def training_signals(jobs):
    scores = read("reward-scores")
    summary = contents("reward-results")
    for r in scores:
        j = jobs[r["id"]]
        w = j[r["arm"]]
        a = w["reader"]
        assert j["start"] == r["start"]
        assert int(r["joint"]) == w["valid"] * a["solved"]
        assert int(r["wrong"]) == int(a["gate"] and not a["solved"])
        assert int(r["tests"]) == w["valid"] * int(a["gate"])
        assert int(r["lookup"]) == sum(f["got_lookup"] for f in w["fields"])
        assert int(r["correct"]) == sum(f["unopposed"] for f in w["fields"])
        w["scores"] = {k: int(v) for k, v in r.items() if k not in ("id", "domain", "arm", "start")}
    assert len(scores) == summary["complete"] * 2
    return {
        k: {
            n: {field: value for field, value in s.items() if field != "omit"}
            for n, s in panel.items()
        }
        for k, panel in summary["results"].items()
    }


def writer_study():
    arms = ("routine", "responsible", "named")
    records = {identity(r): r for r in read("ownership-jobs")}
    stores = {identity(r): r["claims"] for r in lines("ownership-claims")}
    fields = {(r["id"], r["arm"], int(r["field"])): r for r in read("ownership-fields")}
    sessions = {identity(r): r for r in read("continuity-sessions")}
    gates = {identity(r): release_gate(r) for r in read("continuity-gates")}
    assert gates.keys() == sessions.keys()
    events = {(r["id"], r["arm"], int(r["field"])): r for r in read("continuity-fields")}
    answers = {identity(r): r for r in read("continuity-answers")}
    views = {}
    for r in read("continuity-decisions"):
        views.setdefault(identity(r), []).append(r)
    w = contents("ownership-results")
    v = contents("continuity-results")
    stats = {arm: select(w["contrasts"][arm]["got_lookup"], METRICS) for arm in arms[1:]}
    stats["release"] = select(v["all"]["resolved"], METRICS + ("treatment", "comparator"))
    jobs = {}
    for k, a in records:
        rec = records[k, a]
        out = dict(
            arm=a,
            valid=int(rec["pass_intake"]),
            changed=int(rec["changed"]),
            share=float(rec["got_lookup"]),
            tokens=funds(rec),
            trace=rec["session_hash"],
            fields=[],
            mems=[
                dict(
                    text=m["reason"],
                    action=m["action"],
                    sites=[
                        s["path"] + ("" if s["whole"] else ":" + str(s["start"]))
                        for s in m["sites"]
                    ],
                )
                for m in stores[k, a]
                if m["action"] != "removed"
            ],
        )
        if (k, a) in sessions:
            s = sessions[k, a]
            assert s["writer"] == out["trace"] and a in ("routine", "named")
            out["reader"] = session(s, views[k, a], answers[k, a])
            out["reader"]["gate"] = gates[k, a]
        for i in range(6):
            f = fields[k, a, i]
            d = {
                name: int(f[name])
                for name in (
                    "target",
                    "current",
                    "obsolete",
                    "unopposed",
                    "conflict",
                    "invalid",
                    "incomplete",
                    "got_hook",
                    "got_lookup",
                    "cited",
                    "anchored",
                )
            }
            if "reader" in out:
                g = events[k, a, i]
                assert int(g["correct"]) == (out["reader"]["fields"][i]["result"] == "right")
                d.update(routes=g["routes"], old=g["old_routes"])
            out["fields"].append(d)
        assert (
            abs(
                out["share"]
                - sum(f["got_lookup"] for f in out["fields"] if f["target"])
                / sum(f["target"] for f in out["fields"])
            )
            < 1e-7
        )
        job = jobs.setdefault(k, dict(id=k, start=rec["start"]))
        assert job["start"] == rec["start"]
        job[a] = out
    for eq, after, before in (
        ("responsible", "responsible", "routine"),
        ("named", "named", "responsible"),
        ("release", "named", "routine"),
    ):
        items = [j for j in jobs.values() if all(a in j for a in arms)]
        if eq == "release":
            items = [j for j in items if all("reader" in j[a] for a in (after, before))]

        def grade(d):
            return d["reader"]["solved"] if eq == "release" else d["share"]

        ds = [grade(j[after]) - grade(j[before]) for j in items]
        stat = stats[eq]
        assert len(ds) == stat["n"] and abs(sum(ds) / len(ds) - stat["mean"]) < 1e-7
        assert sum(d > 0 for d in ds) == stat["gained"] and sum(d < 0 for d in ds) == stat["lost"]
    attempts = handoffs.channels(jobs, lines, read, contents)
    merge_missing = handoffs.merge(jobs, stats, read, contents)
    walk.attach(jobs, lines, read, contents)
    return dict(
        jobs=jobs,
        stats=stats,
        incomplete=v["missing"],
        signals=training_signals(jobs),
        attempts=attempts,
        width=handoffs.width(jobs, lines, read, contents),
        mergeMissing=merge_missing,
    )


def distance_data():
    from review.distance import calendar as openings
    from review.distance import distance, key

    visits = openings()
    pairs = {key(r): r for r in read("distance-pairs")}
    out = {}
    for proof in lines("distance-citations"):
        i, k = key(proof)
        row = pairs[i, k]
        cells = visits[i]["cells"]
        assert visits[i]["commit"] == proof["revision"]
        citations = []
        for item in proof["citations"]:
            band, gap = distance(cells, item["path"], item["line"])
            assert band != "unknown"
            citations.append(dict(band=band, gap=gap, **select(item, ("path", "line", "test"))))
        assert len(citations) == int(row["citations"])
        assert sum(c["band"] == "inside" for c in citations) == int(row["visible"])
        out[k + "~" + i] = dict(
            revision=proof["revision"],
            citations=citations,
            reads=[select(v, ("path", "start", "end")) for v in cells],
            visible=int(row["visible"]),
            all_out=int(row["all_out"]),
            other_files=int(row["other_files"]),
        )
    assert len(out) == 334 and sum(v["all_out"] for v in out.values()) == 265
    return out


def scope_results(entries):
    """Add the two replays to the corresponding pair without changing the primary row."""
    proposals = {r["id"]: r for r in lines("syntax-responses") if r["accepted"]}
    notes = {r["id"]: r["text"] for r in lines("syntax-text")}
    support = {r["earlier"]: r for r in read("syntax-basis")}
    judgments = {(r["id"], r["earlier"]): r for r in read("syntax-match")}
    cases = {(r["id"], r["earlier"]): r for r in read("syntax-cases")}
    claims = {(r["mode"], r["site"], r["id"], r["earlier"]): r for r in read("file-scope")}
    assert len(proposals) == len(notes) == len(support) == len(judgments) == 20
    assert len(cases) == 26
    for r in entries:
        i, k = r["job"], r["earlier"]
        if (i, k) not in cases:
            assert not r["save"]
            continue
        v = cases[i, k]
        a = {
            field: int(v[field])
            for field in (
                "save",
                "strict",
                "point",
                "chosen_saved",
                "chosen_read",
                "chosen_lookup",
                "first_saved",
                "first_read",
                "first_lookup",
            )
        }
        if not r["save"]:
            assert r["status"] == "format" and k in proposals
            u, f = support[k], judgments[i, k]
            a.update(
                handoff=notes[k],
                status="save",
                selected=proposals[k]["location"],
                evidence=u["grade"],
                rationale=u["reason"],
                placement=u["detail"],
                match=f["grade"],
                why=f["reason"],
                limit=f["scope"],
                extra=True,
            )
        else:
            assert k not in proposals and all(a[f] == r[f] for f in ("save", "strict", "point"))
        for mode, target in (("original", r), ("expanded", a)):
            for site in ("chosen", "first"):
                mark = claims.get((mode, site, i, k), {})
                assert target[site + "_lookup"] == int(bool(int(mark.get("region", 0))))
                target[site + "_file"] = int(bool(int(mark.get("file", 0))))
        r["expanded"] = a
    assert sum(bool(r.get("chosen_file") and r["strict"]) for r in entries) == 1
    assert sum(bool(r.get("expanded", {}).get("strict")) for r in entries) == 3


def site_grid(entries, authors):
    from review.site_frame import frame_for

    trials = {w["id"]: w["sites"] for g in lines("site-grid") for w in g["writers"]}
    reached = {
        (r["earlier"], r["id"]): r
        for r in frame_for()[0]
        if r["decision"] in ("preserve", "revise")
    }
    assert len(reached) == len(entries)
    for r in entries:
        k = r["earlier"]
        probe = reached[k, r["job"]]
        assert probe["decision"] == r["assessment"] and probe["search"] == (r["rank"] <= 5)
        assert 0 < len(r["options"]) == probe["size"]
        sites = []
        for j, site in enumerate(trials[k]):
            assert site["spans"] == [r["options"][j]]
            sites.append(site["registered"][0] if site["written"] else "")
        r["grid"] = dict(
            commit=authors[k]["commit"],
            order=authors[k]["menu"],
            hits=sorted(probe["hits"]),
            sites=sites,
        )


def calendar(preview=False):
    """Keep the selected note and the wide pointers distinct through the entire display."""
    from datetime import datetime

    schedule = {
        (s["id"], s["role"]): datetime.fromisoformat(s["at"])
        for s in map(json.loads, (ROOT / "results/replay-stream.jsonl").read_text().splitlines())
    }
    planned = {r["id"]: r for r in lines("forecast")}
    distances = distance_data()

    def pair(s):
        return s["id"], s["earlier"]

    times = {pair(r): r for r in read("age-pairs")}
    notes, early, late, predictions, audits, writers = {}, {}, {}, {}, {}, {}
    if not preview:
        notes = {r["id"]: r["text"] for r in lines("forecast-text")}
        early = {r["earlier"]: r for r in read("forecast-basis") if r["first"] == r["number"]}
        late = {pair(r): r for r in read("forecast-match")}
        predictions = {pair(r): r for r in read("forecast-cases")}
        writers = {r["id"]: r for r in read("forecast-writers")}
        audits = {pair(r): r for r in read("changes-cases")}
        assert len(predictions) == 411 and len(audits) == 19398
    out = []
    for e in read("inspection-pairs"):
        if e["calendar"] != "1" or e["assessment"] not in ("revise", "preserve"):
            continue
        i, k = pair(e)
        at, following, end = schedule[k, "writer"], schedule[i, "reader"], schedule[i, "writer"]
        assert at < following <= end
        assert (following - at).days == int(times[i, k]["days"])
        row = dict(
            id=f"{k}~{i}",
            earlier=k,
            job=i,
            start=str(at.date()),
            next=str(following.date()),
            end=str(end.date()),
            days=(following - at).days,
            newer=int(times[i, k]["newer"]),
            **select(
                e,
                (
                    "project",
                    "earlier_pr",
                    "pr",
                    "issue",
                    "earlier_issue",
                    "interpretation",
                    "assessment",
                    "support",
                ),
            ),
            rank=int(e["bm25"]),
            read=int(e["automatic"]),
            lookup=int(e["regional"]),
            options=planned[k]["spans"],
        )
        if row["support"] == "code":
            row["distance"] = distances[row["id"]]
        if not preview:
            link, audit = predictions[i, k], audits[i, k]
            assert e["assessment"] == audit["assessment"] == link["kind"]
            row.update(
                {
                    f: int(audit[f])
                    for f in (
                        "raised",
                        "pending",
                        "checked",
                        "proposal",
                        "files",
                        "saved",
                        "unresolved",
                    )
                }
            )
            row["status"] = link["status"]
            row.update(
                {
                    f: int(link[f])
                    for f in (
                        "save",
                        "strict",
                        "point",
                        "chosen_saved",
                        "chosen_read",
                        "chosen_lookup",
                        "first_saved",
                        "first_read",
                        "first_lookup",
                    )
                }
            )
            if row["save"]:
                assert k in notes and (i, k) in late and k in early
                row.update(
                    handoff=notes[k],
                    selected=int(writers[k]["location"]),
                    evidence=early[k]["grade"],
                    rationale=early[k]["reason"],
                    placement=early[k]["detail"],
                    match=late[i, k]["grade"],
                    why=late[i, k]["reason"],
                    limit=late[i, k]["scope"],
                )
        out.append(row)
    assert len(out) == len({r["id"] for r in out}) == 411
    assert sum(e["assessment"] == "revise" for e in out) == 64
    if not preview:
        scope_results(out)
        site_grid(out, planned)
    return sorted(out, key=lambda r: (r["project"], r["start"], r["next"], r["id"]))


def retrieval():
    from collections import defaultdict

    from review.decision_stability import key, selections

    catalog = read("inventory")
    repeat = {key(r): r for r in read("revisit-checks")}
    controls = {key(r): r for r in read("control-pairs")}
    stats = contents("control-results")
    outcomes = read("decision-stability")
    comparisons = {}
    ranks = defaultdict(list)
    for scope in ("additional", "all"):
        jobs = defaultdict(list)
        for r in controls.values():
            if scope == "additional" and int(r["history"]):
                continue
            jobs[r["id"]].append(dict(r, **{k: int(r[k]) for k in ("regional", "combined", "log")}))
        for mode in ("regional_budget", "cap1", "cap3"):
            tag = scope + "/" + mode
            base = stats[scope][mode]["methods"]
            sides = [base["observed"], base["log_combined" if mode == "regional_budget" else "log"]]
            totals = [int(s["inspected"]) for s in sides]
            chosen = list(selections(jobs, mode))
            assert [sum(len(side) for side in dirs) for dirs in zip(*chosen)] == totals
            for a, b in chosen:
                for k in a | b:
                    ranks[k].append([tag, int(k in a) + 2 * int(k in b)])
            summary = {}
            for result in outcomes:
                if (result["scope"], result["mode"]) != (scope, mode):
                    continue
                summary[result["objective"]] = {
                    k: int(v) for k, v in result.items() if k not in ("scope", "mode", "objective")
                }
            assert len(summary) == 2
            comparisons[tag] = dict(records=totals, **summary)

    def note(r):
        return [r["assessment"], r["support"], r["interpretation"]]

    pairs = []
    for r in catalog:
        k = key(r)
        links = [r[v] for v in ("earlier_issue", "earlier_pr", "issue", "pr")]
        assert all(u.startswith("https://github.com/") for u in links)
        rec = dict(
            project=r["project"],
            links=links,
            age=round(float(r["age_days"]), 1),
            first=note(r),
            prior=r["labels"].split("|"),
        )
        if k in repeat:
            rec["recheck"] = note(repeat[k])
        if k in controls:
            row = controls[k]
            rec["control"] = note(row)
            rec["initial"] = int(row["history"])
            rec["selected"] = dict(ranks[k])
        pairs.append(rec)
    assert len(pairs) == 3966 and len(repeat) == 145 and len(controls) == 2522
    return dict(pairs=pairs, compare=comparisons)


def from_request(entries):
    places = {e["id"]: e for e in lines("issue-locations")}
    by = {(e["job"], e["earlier"]): e for e in entries}
    with (D / "issue-pairs.csv").open(encoding="utf-8") as stream:
        for r in csv.DictReader(stream):
            if r["label"] not in ("preserve", "revise"):
                continue
            e = by[r["id"], r["earlier"]]
            group = e.setdefault("request", {})
            assert e["assessment"] == r["label"] and e["support"] == r["support"]
            assert r["method"] not in group
            group[r["method"]] = {
                k: int(r[k])
                for k in (
                    "read",
                    "lookup",
                    "either",
                    "cited_lines",
                    "returned_lines",
                    "any_line",
                    "all_lines",
                    "discussions",
                    "blame",
                    "recent",
                    "history",
                )
            }
    source = contents("issue-results")
    for e in entries:
        q = e["request"]["edit"]
        assert q["read"] == e["read"] and q["lookup"] == e["lookup"]
        assert set(e["request"]) == set(source["by"])
        if "distance" in e:
            assert q["returned_lines"] == e["distance"]["visible"]
        r = places[e["job"]]
        e["query"] = dict(
            rev=r["commit"],
            files=r["matched_files"],
            cells=[[c["path"], c["start"], c["end"]] for c in r["cells"]],
        )
    for policy, report in source["by"].items():
        for label in ("preserve", "revise"):
            subset = [e["request"][policy] for e in entries if e["assessment"] == label]
            for k in ("read", "lookup", "either", "history", "any_line", "all_lines"):
                assert sum(r[k] for r in subset) == report[label][k]["pairs"]
    return entries


def conditional_locations(entries):
    """Verify the displayed policy, the hypothetical matrix and the separate live store."""
    from review.site_choices import LOCATIONS

    scores = {r["id"]: r for r in read("site-choices")}
    assert len(scores) == 867
    fits = {r["id"]: r for r in read("site-fitted")}
    training = {
        r["id"]: r
        for r in lines("site-training")
        if r["scope"] == "other" and r["fit"] == "preserve"
    }
    methods = ("other_all", "other_preserve", "other_paths")
    summary = contents("site-transfer")["policies"]
    assert scores.keys() == fits.keys() == training.keys()
    actual = {
        (r["earlier"], r["id"]): r
        for r in read("site-reach")
        if r["decision"] in ("preserve", "revise")
    }
    stats = contents("site-results")
    for r in entries:
        k = r["earlier"]
        z = r["grid"]
        choices = scores[k]
        c = actual.pop((k, r["job"]))
        assert r["assessment"] == c["decision"] and int(c["search"]) == (r["rank"] <= 5)
        z["picks"] = {name: int(choices[name]) for name in LOCATIONS}
        assert z["picks"]["first"] == 0 and z["picks"]["display"] == z["order"][0]
        for name, value in z["picks"].items():
            assert value in z["order"] and int(c["pick_" + name]) == (value in z["hits"])
        fit = training[k]
        assert fit["at"] == int(fits[k]["at"]) and (not fit["latest"] or fit["latest"] < fit["at"])
        z["picks"].update({name: int(fits[k][name]) for name in methods})
        assert fit["chosen"] == z["picks"]["other_preserve"]
        z["training"] = select(fit, ("at", "contributors", "n", "latest", "values"))
        z["returns"] = {k: int(c[k]) for k in ("deployed", "hook", "file", "regional")}
        z["stable"] = bool(int(choices["plain_same"]))
    assert not actual
    for name in ("preserve", "revise"):
        group = [r["grid"] for r in entries if r["assessment"] == name]
        counts = stats[name]["full"]
        for key in LOCATIONS:
            assert sum(g["picks"][key] in g["hits"] for g in group) == counts["pick_" + key]["n"]
        for key in methods:
            assert sum(g["picks"][key] in g["hits"] for g in group) == summary[key][name]
        for key in ("deployed", "hook", "file", "regional"):
            assert sum(g["returns"][key] for g in group) == counts[key]["n"]
    return entries


def nominations():
    one = {r["id"]: r for r in read("content-review")}
    cases = []
    for rec in read("nomination-jobs"):
        if rec["stratum"] == "not_sampled":
            continue
        q = one.pop(rec["id"])
        assert q["stratum"] == rec["stratum"] and q["assessment"] == rec["single_label"]
        cases.append(
            dict(
                **select(
                    q,
                    (
                        "id",
                        "project",
                        "earlier",
                        "earlier_pr",
                        "pr",
                        "interpretation",
                        "source",
                        "assessment",
                        "support",
                    ),
                ),
                **select(rec, ("stratum", "comparison", "in_schedule", "considered")),
                pool=int(rec["pool"]),
                jobs=rec["decisions"].split("|") if rec["decisions"] else [],
            )
        )
    assert not one and len(cases) == 127
    return cases


def core():
    native = {}
    for name in ("contracts", "handoff", "joined", "inline"):
        native.update(load_native(name))
    sources = public_sources()
    followups(sources)
    opening(sources, "ticket")
    public = {name: public_data(name) for name in PUBLIC}
    public["ticket"] = tickets.view(
        sources,
        read("tickets-sessions"),
        lines("ticket-returns"),
        read("available-evidence"),
        read("ticket-splits") if contents("ticket-explanations")["n"] else [],
        contents("ticket-results"),
    )
    public["unmarked"] = tickets.unannounced(sources, read, lines, contents)
    return dict(
        histories=cases(),
        estimates=effect_index(),
        threadT={n: cutoff(n, 0.05) for n in (56, 58, 114)},
        native=native,
        repeated={r["id"]: r for r in read("recurrence")},
        recurring=contents("replication-results")["delta"],
        variation=repeat_changes(sources),
        sources=sources,
        writing=writer_study(),
        calendar=from_request(conditional_locations(calendar())),
        authors=authors.show(read, lines, contents),
        cited=citations.join(read),
        reviews=reviews.show(read),
        reports=reports.adapters(reports.show(read, lines, D), read),
        ratify=ratify.show(lines, contents, read),
        dates=dates.show(lines, read, contents),
        displays=displays.show(lines, read, contents),
        acceptance=acceptance.show(lines, read, contents),
        advisor=advisor.show(read, contents),
        retrieval=retrieval(),
        nominations=nominations(),
        revisions=revisions.calendar(sources, lines, read, contents),
        public=public,
    )


def export(payload, output: Path):
    here = Path(__file__).resolve().parent
    text = (here / "base.html").read_text()
    js = (here / "read.js").read_text().replace("/*CALENDAR*/", (here / "calendar.js").read_text())
    js = js.replace("/*RELEASE*/", (here / "release.js").read_text())
    js = js.replace("/*TRIAGE*/", (here / "triage.js").read_text())
    js = js.replace("/*REWARD*/", (here / "reward.js").read_text())
    js = js.replace("/*HANDOFFS*/", (here / "handoffs.js").read_text())
    js = js.replace("/*REVISIONS*/", (here / "revisions.js").read_text())
    js = js.replace("/*REPEATS*/", (here / "repeats.js").read_text())
    js = js.replace("/*NOMINATIONS*/", (here / "nominations.js").read_text())
    js = js.replace("/*CITATIONS*/", (here / "citations.js").read_text())
    js = js.replace("/*AUTHORS*/", (here / "authors.js").read_text())
    js = js.replace("/*REVIEWS*/", (here / "reviews.js").read_text())
    js = js.replace("/*REPORTS*/", (here / "reports.js").read_text())
    js = js.replace("/*STATUS*/", (here / "status.js").read_text())
    js = js.replace("/*DATES*/", (here / "dates.js").read_text())
    js = js.replace("/*DISPLAYS*/", (here / "displays.js").read_text())
    js = js.replace("/*ACCEPTANCE*/", (here / "acceptance.js").read_text())
    js = js.replace("/*ADVISOR*/", (here / "advisor.js").read_text())
    js = js.replace("/*QUEUE*/", (here / "queue.js").read_text())
    js = js.replace("/*TICKETS*/", (here / "tickets.js").read_text())
    js = js.replace("/*TRANSFER*/", (here / "transfer.js").read_text())
    js = js.replace("/*REQUEST*/", (here / "request.js").read_text())
    js = js.replace("/*RETRIEVAL*/", (here / "retrieval.js").read_text())
    js = js.replace("/*OVERVIEW*/", (here / "overview.js").read_text())
    js = js.replace("/*EFFECTS*/", (here / "effects.js").read_text())
    css = (here / "read.css").read_text()
    raw = json.dumps(payload, ensure_ascii=True, allow_nan=False, separators=(",", ":"))
    raw = raw.replace("<", r"\u003c").replace(">", r"\u003e").replace("&", r"\u0026")
    text = text.replace("/*CSS*/", css).replace("/*SCRIPT*/", js).replace("/*DATA*/", raw)
    assert "/*DATA*/" not in text and "/*CSS*/" not in text
    output.parent.mkdir(exist_ok=True, parents=True)
    output.write_text(text)
    print(output, output.stat().st_size)


if __name__ == "__main__":
    export(core(), ROOT / "output/evidence.html")
