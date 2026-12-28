"""Follow a reported decision into later edits without assuming either tool use or harm."""

import re
from datetime import datetime, timezone


def number(r, names):
    return {k: int(r[k]) for k in names.split()}


def repository(name):
    return "swiftlang/swift-syntax" if name == "apple/swift-syntax" else name


def show(read, lines, root, *, access=True):
    stories = {v["n"]: v for v in read("channel-choices") if v["main"] == "1"}
    cases = {}
    for r in read("channel-updated"):
        k = r["n"]
        v = stories.pop(k)
        assert all(v[f] == r[f] for f in ("project", "url", "landing", "has_reason"))
        project = repository(v["project"])
        assert re.fullmatch(r"[\w.-]+/[\w.-]+", project)
        assert r["url"].startswith("https://github.com/")
        assert re.fullmatch("[a-f0-9]{40}", r["landing"])
        day = datetime.fromtimestamp(int(v["integrated"]), timezone.utc).date()
        cases[k] = dict(
            id=k,
            project=project,
            day=str(day),
            **{
                f: v[f]
                for f in ("url", "claim", "reason", "landing", "land", "assessment", "source")
            },
            **number(v, "change_why has_reason"),
            **number(r, "original_why original_choice wide_why"),
            detail=r["reading"],
            follow=v["returns_note"],
            events=[],
            edits=[],
        )
    assert not stories and len(cases) == 55
    notes = {
        p[0]: p[3]
        for p in (
            line.split("\t") for line in (root / "questions/upkeep.tsv").read_text().splitlines()
        )
    }
    sites = {str(r["n"]): r for r in lines("upkeep-sites")}
    for s in read("upkeep-review"):
        k = s["n"]
        c = cases[k]
        p = sites.pop(k)
        assert s["path"] == p["path"] and c["landing"] == p["landing"] and c["land"] == "L"
        c["site"] = dict(
            path=s["path"],
            line=p["line"],
            state=s["state"],
            status=s["status"],
            amend=s["amend"],
            visits=int(s["visits"]),
            first=s["first_amend"],
            warning=s["tip_alert"],
        )
        c["follow"] = notes.pop(k)
    assert not notes and not sites
    reasons = {}
    for line in (root / "questions/renew.tsv").read_text().splitlines():
        n, start, end, _, why = line.split("\t")
        for i in range(int(start), int(end) + 1):
            reasons[n, i] = why
    screens = {(r["n"], r["pos"]): r for r in read("renew-screens")}
    history = {(r["n"], r["pos"]): r for r in read("upkeep-events")}
    for r in read("renew-actions"):
        n, pos = r["n"], r["pos"]
        i = int(r["index"])
        u = history[n, pos]
        s = screens.pop((n, pos))
        assert all(u[k] == r[k] == s[k] for k in ("action", "kind"))
        assert re.fullmatch(r"[a-f0-9]{40}", u["revision"])
        assert int(s["drift"]) == int(r["old"]) and int(s["fresh"]) == int(r["old_new"])
        point = dict(
            **number(r, "pos index shown writes trigger"),
            **number(s, "fresh drift file literal near days30 repeat_words"),
            days=int(u["days"]),
            rev=u["revision"],
            kind=r["kind"],
            action=r["action"],
            op=r["actual"],
        )
        if r["shown"] == "1":
            point["why"] = reasons.pop((n, i))
        cases[n]["edits"].append(point)
    assert not reasons and not screens
    actual = {(r["n"], r["revision"]): r for r in read("report-access")} if access else {}
    for r in read("report-ranks"):
        n, rev = r["n"], r["rev"]
        assert re.fullmatch("[a-f0-9]{40}", rev)
        c = cases[n]
        assert c["landing"] == r["origin"]
        assert bool(c["events"]) == (r["first"] == "False")
        d = dict(
            rev=rev,
            kind=r["kind"],
            action=r["action"],
            via=r["earlier"] == "True",
            file=r["file"] == "True",
            **number(r, "days pos gap paths git patch talk combined combined_exact"),
        )
        if access:
            v = actual.pop((n, rev))
            assert d["pos"] == int(v["pos"]) and d["file"] == bool(int(v["path"]))
            d.update(
                state=v["state"],
                old_resolution=v["old_resolution"],
                new_resolution=v["new_resolution"],
                **number(
                    v,
                    "registered old_whole old_region old_region_here new_whole new_region new_region_here",
                ),
            )
        c["events"].append(d)
    assert not actual
    for item in read("linked-sources"):
        n = item["n"]
        t = cases[n]
        assert not t["original_why"] and t["has_reason"] == 1
        assert item["url"].startswith(
            ("https://bugzilla.redhat.com/show_bug.cgi?id=", "https://github.com/")
        )
        t.setdefault("leads", []).append(
            dict(date=item["utc"][:10], url=item["url"], text=item["point"])
        )
    jobs = list(cases.values())
    assert sum(len(c["events"]) for c in jobs) == 62
    edits = [v for c in jobs for v in c["edits"]]
    assert len(edits) == 1659
    assert [sum(a[m] for a in edits) for m in ("drift", "fresh", "shown", "writes")] == [
        284,
        15,
        66,
        32,
    ]
    assert [
        sum(c[m] for c in jobs) for m in ("has_reason", "change_why", "wide_why", "original_why")
    ] == [37, 8, 22, 30]
    return dict(jobs=jobs, access=access)


def adapters(data, read):
    """No simulated participant, just the checked delivery and matched alternatives."""
    notices = {(r["n"], int(r["pos"])): r for r in read("report-notices")}
    assert data["access"] and len(notices) == 62
    entries = {}
    clients = ("lookup", "codex", "claude-code")
    for r in read("report-deliveries"):
        n, pos, side = r["n"], int(r["pos"]), r["arm"]
        key = (n, pos, side)
        assert key not in entries
        values = {}
        for client in clients:
            for lens in ("local", "first", "full", "control"):
                name = client + "_" + lens
                if lens == "control" and not int(r["control"]):
                    continue
                term = name if client == "lookup" else name + "_recovered"
                flag = int(r[term])
                if client != "lookup" and not flag and int(r[name + "_suggest_only"]):
                    flag = -1
                values[name] = flag
        entries[key] = values
    assert len(entries) == 3556
    for c in data["jobs"]:
        for v in c["events"]:
            k = c["id"], v["pos"]
            row = notices.pop(k)
            assert repository(row["project"]) == c["project"]
            v["returns"] = {}
            for side in ("old", "new"):
                a = entries.get((*k, side), {})
                assert bool(a) == bool(v[side + "_whole"])
                assert int(a.get("lookup_local", 0)) == v[side + "_region"]
                for client in clients:
                    for mode in ("first", "local", "full"):
                        key = client + "_" + mode
                        assert (a.get(key) == 1) == bool(int(row[side + "_" + key]))
                v["returns"][side] = a
    assert not notices
    return data
