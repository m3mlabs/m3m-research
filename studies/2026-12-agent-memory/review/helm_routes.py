"""Check where the placed Helm records could have been found before and during review."""

import hashlib
from collections import Counter

if __package__:
    from .citation_frame import PAPER, histories
    from .verify import records
else:
    from citation_frame import PAPER, histories
    from verify import records


CODE = "pkg/lint/rules/template.go"
QUIET = "cmd/helm/testdata/output/lint-quiet-with-"
ACTION = "pkg/action/lint_test.go"
SITES = {
    "validation": CODE + ":191-194",
    "call": CODE + ":52-54",
    "fixture": QUIET + "error.txt:4-4",
}
MISSING = "e69de29bb2d1d6434b8b29ae775ad8c2e48c5391"


def targets(r):
    return set(r["targets"].values()) | {f for paths in r["hunks"].values() for f in paths}


def histories_check(a):
    assert len(a) == 23
    (d,) = records("helm-search")
    c = d["commits"]
    assert [r["head"] for r in [a[0], *a[14:]]] == [
        c[k]["head"] for k in (2, 3, 4, 5, 6, 7, 8, 9, 11, 12)
    ]
    events = next(t["events"] for t in histories() if t["project"] == "helm/helm")
    pos = {r[0]: i for i, r in enumerate(events)}
    main = [*a[:15], *a[21:]]
    assert all(pos[r["parent"]] + 1 == pos[r["head"]] for r in main)
    assert [pos[r["head"]] for r in main] == sorted(set(pos[r["head"]] for r in main))
    assert [r["stage"] for r in a] == ["saved"] + ["history"] * 13 + ["base"] + ["branch"] * 6 + [
        "parent",
        "landed",
    ]
    assert a[9]["head"].startswith("726b2f6f0")
    for i in range(15, 21):
        assert a[i]["parent"] == a[i - 1]["head"]
        assert (
            a[i]["base"]
            == [
                a[14]["head"],
                c[5]["parents"][1],
                c[5]["parents"][1],
                c[7]["parents"][1],
                c[7]["parents"][1],
                c[7]["parents"][1],
            ][i - 15]
        )
    return pos


def registration(item, choice, tier, site):
    text = next(
        t[2:]
        for t in (PAPER / "helm-placements.md").read_text(encoding="utf-8").splitlines()
        if t.startswith("> ")
    )
    assert item["tag"] == hashlib.sha256(text.encode()).hexdigest()
    assert item["choice"] == choice and item["tier"] == tier
    assert item["tried"] == [dict(sites=[site], accepted=True)]


def status(o, proposed, alert=False, show=False, moved=False):
    if not alert and not show:
        assert o is None
    else:
        expected = ["proposals"] if proposed else []
        if alert:
            expected.append("raises")
        assert o and o["sections"] == expected
        assert o["unchanged"] == (moved or not alert)


def placement(a):
    histories_check(a)
    for k, s in SITES.items():
        for t in ("proposed", "confirmed"):
            registration(a[0]["tried"][k + "_" + t], k, t, s)
    assert a[0]["objects"][QUIET + "warning.txt"] == MISSING
    assert sum(len(targets(r)) for r in a) == 221
    for i, r in enumerate(a):
        q = r["targets"]
        assert set(r["objects"]) == {CODE, q["error"], q["warning"]}
        prefix = QUIET if i < 9 else QUIET.replace("cmd/helm/", "pkg/cmd/")
        assert q["error"] == prefix + "error.txt" and q["warning"] == prefix + "warning.txt"
        assert q["file"] == CODE and q["distant"] == CODE + ":1"
        branch = 15 <= i <= 20
        changed = branch or i == 22
        for place in SITES:
            p, c = [r["records"][place + "_" + t] for t in ("proposed", "confirmed")]
            fixture = place == "fixture"
            expected = (
                ("missing" if changed else "moved" if i >= 9 else "resolved")
                if fixture
                else ("broken" if changed else "resolved")
            )
            for k in ("visible", "at", "drift", "matches"):
                assert p[k] == c[k]
            assert c["at"] == c["visible"]
            assert c["at"]["resolution"] == expected
            assert c["drift"] == (expected != "resolved")
            hits = set(c["matches"])
            assert c["matches"] == sorted(hits) and hits <= targets(r)
            if expected == "missing":
                assert not hits
            elif expected == "broken":
                assert hits == {s for s in targets(r) if s.startswith(CODE)}
            else:
                wanted = (
                    {"error"}
                    if fixture
                    else (
                        {"file", "control", "optional"}
                        if place == "call"
                        else {"file", "validation"}
                    )
                )
                assert hits & set(q.values()) == {q[t] for t in wanted}
                if i > 0 and i != 9:
                    assert hits <= set(q.values())
            for o, prop in ((c, False), (p, True)):
                fire = i == 9 if fixture else i in (15, 17, 18, 19, 22)
                show = prop and (i == 0 or (not fixture and 1 <= i <= 13 and i != 9))
                status(o["step"], prop, fire, show, fire and i == 9)
                assert ("aggregate" in o) == branch
                if branch:
                    status(o["aggregate"], prop, not fixture)
                for k in ("step", "aggregate"):
                    if o.get(k):
                        assert o[k]["site"] == o["at"]
    return Counter(r["stage"] for r in a)


def intervention(rows, follow):
    assert len(rows) == len(follow) == 23
    assert sum(len(targets(r)) for r in follow) == 325
    assert follow[0]["tried"]["fixture"] == rows[0]["tried"]["fixture_confirmed"]
    registration(follow[0]["tried"]["assertion"], "assertion", "confirmed", ACTION + ":156-157")
    assert [i for i, r in enumerate(follow) if "move" in r] == [9]
    move = follow[9]["move"]
    assert move["action"] == "confirm"
    assert move["basis"] == "8d9ccf926e9780607424576ed4df8bc1cc04279ffc65f19fe0a2405b803e77f3"
    assert move["before"] == follow[9]["records"]["leave"]["at"]
    assert move["after"] == follow[9]["records"]["act"]["at"]
    assert move["before"]["found"] == move["after"]["path"] == rows[9]["targets"]["error"]
    assert move["before"]["start"] == move["after"]["start"] == 4
    assert move["before"]["end"] == move["after"]["end"] == 4
    blobs = []
    for i, (row, f) in enumerate(zip(rows, follow)):
        assert row["head"] == f["head"] and targets(row) <= targets(f)
        assert f["extra"]["name"] == ACTION
        blobs.append(f["extra"]["blob"])
        a = f["records"]
        idle, m, t = a["leave"], a["act"], a["assertion"]
        common = [v for v in idle["matches"] if v in targets(row)]
        assert dict(idle, matches=common) == row["records"]["fixture_confirmed"]
        if i < 9:
            assert idle == m
        branch = 15 <= i <= 20
        changed = branch or i == 22
        late = i in (19, 20, 22)
        q = f["targets"]
        assert q["error"] == row["targets"]["error"] and q["fixture"] == q["error"] + ":4"
        assert m["at"]["resolution"] == ("broken" if changed else "resolved")
        assert m["drift"] == changed and m["at"]["path"] == q["error"]
        test = t["at"]
        assert test["resolution"] == "resolved"
        assert test["drifted"] == t["drift"] == late and test["path"] == ACTION
        assert q["strict"] == ACTION + ":" + str(test["start"])
        assert q["action"] == ACTION and q["top"] == ACTION + ":1"
        assert test["end"] == test["start"] + 1
        for h, step, agg in ((m, i in (15, 19, 22), True), (t, i in (19, 22), late)):
            assert h["visible"] == h["at"]
            status(h["step"], False, step)
            assert ("aggregate" in h) == branch
            if branch:
                status(h["aggregate"], False, agg)
            for k in ("step", "aggregate"):
                if h.get(k):
                    assert h[k]["site"] == h["at"]
        err = sorted(z for z in targets(f) if z.startswith(q["error"]))
        assert idle["matches"] == ([] if changed else err) and m["matches"] == err
        lines = {ACTION, q["strict"]}
        if i == 0 or late:
            lines.add(q["strict"] + "-" + str(test["end"]))
        assert t["matches"] == sorted(lines)
    assert [i for i in range(1, 15) if blobs[i] != blobs[i - 1]] == [2, 4]
    return len(follow)


def hooks(main, follow, rows):
    seen = set()
    common = {}
    tallies = Counter()
    whole = {"file", "explicit"}
    for r in rows:
        i, k, read = r["visit"], r["site"], r["read"]
        assert i in (14, 15, 19, 22) and (i, k, read) not in seen
        seen.add((i, k, read))
        q = follow[i]["targets"]
        if k in ("validation", "call"):
            place = main[i]["records"][k + "_confirmed"]
            path, word, fields = CODE, "validateTemplatesDir", {"validation", "control"}
        elif k == "assertion":
            place = follow[i]["records"][k]
            path, word, fields = ACTION, "result.Errors", {"strict"}
        else:
            assert k in ("act", "leave")
            place = follow[i]["records"][k]
            path, word, fields = q["error"], "templates/", {"fixture"}
        commands = {
            "file": ("cat " + path, path),
            "top": ("sed -n '1p' " + path, path + ":1"),
            "project": ("rg -n " + word, None),
            "explicit": ("rg -n " + word + " " + path, None),
            "history": ("git grep -n " + word + " HEAD", None),
        }
        for key in fields:
            spec = q[key].split(":")[1].replace("-", ",")
            commands[key] = ("sed -n '" + spec + "p' " + path, q[key])
        assert (r["command"], r["target"]) == commands[read]
        empty = read == "explicit" and k in ("act", "leave") and i == 15
        assert r["code"] == int(empty) and (r["lines"] == 0) == (r["bytes"] == 0) == empty
        if empty:
            assert r["signature"] == hashlib.sha256(b"").hexdigest()
        stamp = (r["signature"], r["bytes"], r["lines"])
        assert stamp == common.setdefault((i, r["command"]), stamp)
        assert r["codex"] == r["claude-code"]
        body = r["codex"]["returned"]
        intro = r["codex"]["start"]
        assert not any(intro[v] for v in ("reason", "part", "suggestion"))
        active = path in place["matches"]
        if r["target"]:
            if read == "top":
                lookup = place["at"]["resolution"] == "broken"
            else:
                lookup = r["target"] in place["matches"]
            assert r["lookup"] == lookup
        else:
            assert "lookup" not in r
        shown = (read in whole and active) or (
            read in fields and r["lookup"] and place["at"]["resolution"] != "broken"
        )
        assert body["reason"] == body["part"] == shown
        assert body["suggestion"] == (active and read not in ("project", "history") and not shown)
        assert bool(body["chars"]) == (shown or body["suggestion"])
        tallies[("hits" if shown else "hints" if body["suggestion"] else "empty")] += 1
    assert len(seen) == 128 and tallies == dict(hits=42, hints=34, empty=52)
    return tallies


if __name__ == "__main__":
    main = records("helm-routes")
    print("Helm route visits", placement(main))
    follow = records("helm-confirm")
    print("Move and assertion", intervention(main, follow))
    print("Helm hook outcomes per client", hooks(main, follow, records("helm-hooks")))
