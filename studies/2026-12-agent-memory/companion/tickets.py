"""Link the full-checkout issue sessions to the earlier no-tools comparison."""

ARMS = ("archive", "summary", "source")
CHECKS = (
    "whole_issue",
    "separate",
    "discussion",
    "thread",
    "target",
    "handoff",
    "search_hook",
    "read_hook",
    "manual",
    "start",
    "search",
    "history",
)
CREDIT = ("request", "discussion", "comment", "handoff", "extra", "revised_only")


def chronology(raw):
    # The original return index includes SessionStart and failed tool returns.
    # Show the evidence-bearing events and searches, never the participant text.
    for r in raw["returns"]:
        event = []
        if r.get("failed"):
            event.append("Failed")
        else:
            if r.get("issue"):
                event.append("Request")
            if r.get("thread"):
                event.append("Full discussion")
            elif r.get("whole"):
                event.append(f"Comments × {len(r['whole'])}")
            if r.get("part"):
                event.append("Partial comment")
            if raw["target"] and raw["target"] in r.get("whole", []):
                event.append("Nominated comment")
            for via, mode in [("automatic", "Automatic"), ("explicit", "Explicit")]:
                marker = r.get(via)
                if marker in ("whole", "part"):
                    detail = "note" if marker == "whole" else "fragment"
                    event.append(mode + " " + detail)
        if r.get("search"):
            event.append("Search")
        if r.get("history"):
            event.append("History")
        if event:
            yield [r["step"], r["tool"], r["before"], ", ".join(event)]


def compare(jobs, results):
    stats = {}
    for contrast, report in results["comparisons"].items():
        test, base = contrast.split("_")
        observed = report["observed"]
        n = observed["n"]
        assert n == len(jobs) == 114
        x = report["main"]
        for a, tag in [(test, "treated"), (base, "base")]:
            assert sum(v[a][0]["ok"] for v in jobs.values()) == observed[tag]
        assert x["gained"] == observed["wins"] and x["lost"] == observed["losses"]
        stats[test + "_vs_" + base] = dict(
            **x, treatment=observed["treated"] / n, comparator=observed["base"] / n
        )
    return stats


def sessions(rows, traces, assessments, physical, arms):
    raw = {r["session"]: r for r in traces}
    judgments = {r["session"]: r for r in assessments}
    assert len(raw) == physical == len(traces)
    assert len(judgments) == len(assessments) == 24 * len(arms)
    jobs = {}
    for row in rows:
        k, a, h = row["id"], row["arm"], row["session_hash"]
        assert raw[h]["id"] == k and raw[h]["arm"] == (row["reuse"] or a)
        j = jobs.setdefault(k, {})
        assert a not in j
        timeline = list(chronology(raw[h]))
        watch = int(row["timing"])
        before = {key: int(row["pre_" + key]) if watch else None for key in CHECKS}
        grade = judgments.get(h)
        assert bool(grade) == bool(row.get("choice") not in (None, ""))
        support = None
        if grade:
            support = {k: int(grade[k]) if watch else None for k in CREDIT}
            support.update(
                choice=int(row["choice"]),
                uncertain=int(row["choice_unclear"]),
                selector=int(row["selector"]),
                competing=grade["competing"],
                judgment=grade["judgment"],
                subset=grade.get("subset"),
                clipped=int(grade["clipped"] or 0),
            )
        if watch:
            assert before["handoff"] == any(
                t and " note" in summary for _, _, t, summary in timeline
            )
        j[a] = [
            dict(
                ok=int(row["resolved"]),
                both=int(row["double"]),
                state=row["status"],
                reuse=bool(row["reuse"]),
                patch=row["patch"],
                cost=[int(row[m]) for m in ("input", "read", "write", "output")],
                steps=timeline,
                before=before,
                support=support,
                timing=watch,
                calls=int(row["calls"]),
                edited=int(row["attempts"]) > 0,
                clipped=int(row["clipped"]),
            )
        ]
    assert all(set(j) == set(arms) for j in jobs.values())
    assert all(sum(bool(j[a][0]["support"]) for j in jobs.values()) == 24 for a in arms)
    return jobs


def view(sources, rows, traces, assessments, splits, results):
    assert results["physical"] == 337
    jobs = sessions(rows, traces, assessments, results["physical"], ARMS)
    for r in splits:
        k = r["id"]
        winning = r["winner"]
        assert winning in ("archive", "summary")
        assert jobs[k][winning][0]["ok"] == 1
        assert jobs[k]["archive"][0]["ok"] != jobs[k]["summary"][0]["ok"]
        sources[k]["thread"]["native"] = {
            name: r[name] for name in ("winner", "type", "evidence", "alternative")
        }
    stats = compare(jobs, results)
    primary = stats["summary_vs_archive"]
    assert len(splits) == primary["gained"] + primary["lost"]
    return dict(stats=stats, jobs=jobs)


COPIES = ("absent", "preserved", "available", "linked")
BOUNDARIES = {"preserved": "absent", "linked": "available"}
CHANGES = {
    "preserved_absent": "lost",
    "linked_available": "kept",
    "available_absent": "source",
    "linked_preserved": "source_with_note",
}


def policies(calendar, rows):
    schedules = {}
    for key, row in calendar.items():
        size = row["affected"]
        policies = {}
        for k in COPIES:
            s = row["policies"][k]
            assert s["observations"] == 114
            policies[k] = dict(
                first=s["correct"],
                twice=s["repeated"],
                rates={
                    r: s[r]
                    for r in (
                        "reference",
                        "flat_cache",
                        "raw",
                        "fast_cache",
                        "low_output",
                        "high_output",
                    )
                },
            )
        schedules[size] = dict(
            title=key,
            notes=row["notes"],
            files=row["files"],
            writers=row["writers"],
            projects=row["projects"],
            policies=policies,
        )
    assert set(schedules) == {0, 19, 27, 40, 55, 114}
    curves = {}
    for r in rows:
        series = curves.setdefault(r["grade"] + "_" + r["write"], [])
        n = int(r["absent"])
        assert n == len(series)
        low, high, ordered = (int(r[f]) for f in ("lower", "upper", "ordered"))
        uniform = float(r["uniform"])
        assert low <= ordered <= high and low <= uniform <= high
        if n in schedules and r["write"] == "affected":
            s = schedules[n]["policies"]
            k = "first" if r["grade"] == "resolved" else "twice"
            assert s["preserved"][k] - s["absent"][k] == ordered
        series.append([low, high, ordered, uniform])
    assert len(curves) == 4 and all(len(v) == 115 for v in curves.values())
    return dict(schedules=schedules, curves=curves)


def unannounced(sources, read, lines, contents):
    result = contents("unmarked-results")
    assert result["observed"] == result["planned"] == 446 and result["shared"] == 10
    jobs = sessions(
        read("unmarked-sessions"),
        lines("unmarked-returns"),
        read("comment-choices"),
        result["observed"],
        COPIES,
    )
    retention = contents("retention")
    assessment(sources, jobs, read)
    reports = {tag: result["contrasts"][key] for tag, key in CHANGES.items()}
    reports["preserved_available"] = retention["compared"]
    stats = compare(jobs, dict(comparisons=reports))
    ix = result["contrasts"]["interaction"]["main"]
    assert (
        abs(
            ix["mean"]
            - (stats["preserved_vs_absent"]["mean"] - stats["linked_vs_available"]["mean"])
        )
        < 1e-8
    )
    total = contents("comment-splits")["contrasts"]
    splits = read("comment-splits") if total else []
    assert len(splits) == total
    for s in splits:
        key = s["id"]
        plus = s["note_arm"]
        minus = BOUNDARIES[plus]
        winner = s["winner"]
        assert winner in (plus, minus) and jobs[key][winner][0]["ok"]
        assert jobs[key][plus][0]["ok"] != jobs[key][minus][0]["ok"]
        source = sources[key]["thread"].setdefault("unmarked", {})
        assert plus not in source
        source[plus] = {k: s[k] for k in ("winner", "type", "evidence", "alternative")}
    for a, b in BOUNDARIES.items():
        x = stats[a + "_vs_" + b]
        assert x["gained"] + x["lost"] == sum(s["note_arm"] == a for s in splits)
    assert (
        sum(
            bool(j["absent"][0]["support"] and j["absent"][0]["support"]["subset"] == "extra")
            for j in jobs.values()
        )
        == 14
    )
    return dict(
        stats=stats, jobs=jobs, interaction=ix, **policies(retention["calendar"], read("retention"))
    )


def assessment(sources, jobs, read):
    notes = {r["id"]: r for r in read("carried-notes")}
    timing = {r["session"]: r for r in read("unmarked-discovery")}
    assert set(notes) == set(jobs) and len(timing) == 446
    for k, r in notes.items():
        thread = sources[k]["thread"]
        assert int(thread["number"]) == int(r["number"])
        thread["coverage"] = {
            key: r[key] for key in ("obligation", "selector", "reason", "code", "timing")
        }
        thread["coverage"].update(direct=int(r["direct"]), narrow=int(r["narrow"]))
    seen = set()
    for r in read("carried-sessions"):
        k, a, h = r["id"], r["arm"], r["session"]
        obs = jobs[k][a][0]
        t = timing[h]
        assert (k, r["reuse"] or a) == (t["id"], t["arm"])
        assert obs["ok"] == int(r["full"]) and obs["both"] == int(r["full_twice"])
        assert int(r["selected"]) >= obs["ok"] and int(r["selected_twice"]) >= obs["both"]
        assert (k, a) not in seen
        seen.add((k, a))
        obs["test"] = {
            key: int(r[key])
            for key in ("selected", "selected_twice", "changed", "unclear", "absent")
        }
        obs["discover"] = {
            key: int(t[key])
            for key in (
                "reads",
                "read_ok",
                "read_error",
                "earlier_any",
                "earlier_Grep",
                "earlier_Glob",
                "earlier_Read",
                "earlier_Bash",
                "earlier_manual",
                "earlier_hook",
                "earlier_note",
                "earlier_clipped",
                "exact",
                "prior_note",
                "prior_thread",
                "lookup",
                "ok_lookup",
            )
        }
    assert len(seen) == 456
    extra = [r for r in notes.values() if r["timing"] == "comments"]
    assert len(extra) == 32 and sum(int(r["direct"]) for r in extra) == 20
    assert sum(int(r["narrow"]) for r in extra) == 13
