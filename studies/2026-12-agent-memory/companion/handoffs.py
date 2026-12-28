"""Bundle writer attempts, separable channels of preservation and merged release pairs."""


def width(jobs, lines, read, contents):
    totals = contents("read-width-results")
    assert totals["stores"] == 192 and totals["adapter_differences"] == 0
    policies = {
        "whole": (None, None),
        "repeat": ("again", "again"),
        "range": ("6", "3"),
        "halves": ("3", "3"),
        "thirds": ("2", "3"),
        "single": ("1", "1"),
        "plain": ("lookup", "lookup"),
    }
    keys = {(r["id"], r["arm"], int(r["field"])): r for r in read("ownership-fields")}
    summary = {
        k.removeprefix("claude-code/"): v
        for k, v in totals["counts"].items()
        if k.startswith("claude-code/")
    }
    for rec in lines("read-width"):
        k, a = rec["id"], rec["arm"]
        trial = jobs[k][a]
        trial["probe"] = {}
        for label, (amount, n) in policies.items():
            notes = set()
            for name, choice in [("schema", amount), ("exporter", n)]:
                file = rec["files"][name]
                probe = file["claude-code"]
                assert probe == file["codex"]
                notes.update(probe["initial"]["keys"])
                if choice == "lookup":
                    notes.update(file["lookup"]["keys"])
                elif choice:
                    for hit in probe[choice]:
                        notes.update(hit["keys"])
            items = []
            for idx, cell in enumerate(trial["fields"]):
                if not cell["target"]:
                    continue
                q = keys[k, a, idx]
                current = cell["unopposed"] and bool(
                    notes.intersection(q["current_keys"].split("|"))
                )
                old = bool(notes.intersection(q["obsolete_keys"].split("|")))
                if label == "whole":
                    assert current == cell["got_hook"]
                items.append([idx, int(current), int(old)])
            trial["probe"][label] = items
    for group, counts in summary.items():
        a, start, method = group.split("/")
        seq = [j[a]["probe"][method] for j in jobs.values() if start in ("all", j["start"])]
        assert len(seq) == counts["n"]
        assert sum(x for job in seq for _, x, _ in job) == counts["current"]
        assert sum(x for job in seq for _, _, x in job) == counts["old"]
        assert sum(all(x for _, x, _ in job) for job in seq) == counts["complete"]
        if method == "whole":
            counts["schema"] = totals["schema"][a + "/" + start]
            assert counts["schema"]["n"] == counts["n"]
    return summary


def channels(jobs, lines, read, contents):
    files = {r["key"]: r["reason"] for r in lines("filing-cards")}
    labels = {r["key"]: r for r in read("filing-labels")}
    availability = {(r["id"], r["arm"], int(r["field"])): r for r in read("filing-coverage")}
    assert len(jobs) == 64 and len(availability) == 192 * 6
    for record in lines("writer-attempts"):
        k, a = record["id"], record["arm"]
        item = jobs[k][a]
        assert record["session"] == item["trace"]
        item["operations"] = [
            dict(
                verbs=q["verbs"],
                issued=q["issued"],
                returned=q["result"],
                kind=q["kind"],
                state=q["status"],
                error=q["diagnosis"],
                tickets=q["tickets"],
            )
            for q in record["calls"]
            if q["kind"] != "help"
        ]
        item["docs"] = []
        for i, f in enumerate(item["fields"]):
            r = availability[k, a, i]
            assert f["got_lookup"] == int(r["lookup"]) and f["target"] == int(r["target"])
            f["file"] = int(r["file"])
            f["combined"] = int(r["union"])
    for item in read("filing-recovery"):
        writer = jobs[item["id"]][item["arm"]]
        assert item["writer"] == writer["trace"]
        h = item["key"]
        writer["docs"].append(
            dict(
                path=item["path"],
                body=files[h],
                hash=h,
                judgment=labels[h]["reason"],
                mask=labels[h]["mask"],
            )
        )
    return {a: x["all"] for a, x in contents("writer-friction").items()}


def merge(jobs, stats, read, contents):
    fields = {(r["id"], r["arm"], int(r["field"])): r for r in read("merge-fields")}
    for r in read("merge-sessions"):
        k, a = r["id"], r["arm"]
        job = jobs[k]
        assert r["writer"] == job["responsible"]["trace"] and a in ("files", "both")
        assert int(r["files"]) == len(job["responsible"]["docs"])
        decisions = []
        for j in range(6):
            q = fields[k, a, j]
            decisions.append(
                dict(
                    approval=int(q["approval"]),
                    file=int(q["file_start"]),
                    memory=int(q["memory_start"]),
                    routes=q["memory_routes"],
                    old=q["old_routes"],
                    correct=int(q["correct"]),
                    obsolete=int(q["old_implementation"]),
                )
            )
        job[a] = dict(
            reader=dict(
                solved=int(r["resolved"]),
                trace=r["session_hash"],
                fields=decisions,
                tokens=[int(r[f]) for f in ("input", "read", "write", "output")],
            )
        )
    value = contents("merge-results")
    for group, desired in [("all", None), ("present", True), ("absent", False)]:
        x = value[group]
        pairs = [
            j
            for j in jobs.values()
            if "files" in j and "both" in j and desired in (None, bool(j["responsible"]["docs"]))
        ]
        assert x["n"] == len(pairs)
        if not pairs:
            continue
        counts = [sum(j[a]["reader"]["solved"] for j in pairs) for a in ("files", "both")]
        assert counts == [x["scores"][a]["passed"] for a in ("files", "both")]
        if group == "all":
            assert len(pairs) >= 2
            stats["merge"] = dict(
                n=x["n"],
                mean=x["mean"],
                lower=x["lower"],
                upper=x["upper"],
                alpha=0.05,
                gained=x["wins"],
                lost=x["losses"],
                tied=x["both_pass"] + x["both_fail"],
                treatment=counts[1] / len(pairs),
                comparator=counts[0] / len(pairs),
            )
    return value["missing"]
