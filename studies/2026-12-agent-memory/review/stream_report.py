"""Reconcile the dated review, the first repair and the buffer experiments offline."""

import argparse
import json
import re
from collections import Counter
from datetime import datetime

if __package__:
    from .citation_frame import histories
    from .intent import PAPER, sources
    from .stream_ledger import PHASES, trials
    from .threads import rows
else:
    from citation_frame import histories
    from intent import PAPER, sources
    from stream_ledger import PHASES, trials
    from threads import rows


def read(name):
    return json.loads((PAPER / ("black-" + name + ".json")).read_text(encoding="utf-8"))


def audit_sources():
    with (PAPER / "black-libraries.jsonl").open(encoding="utf8") as f:
        libraries = [json.loads(t) for t in f]
    assert [x["blob"] for x in libraries] == [
        "70e01153d41966e79656d52ce413ffb3c2facd8c",
        "eb4e6620fc65f58c94251b3096547c031981721d",
        "2f4a5245681f0b2685d8ac59a4ad6c605c80d6ce",
        "fab450977ffa7cc4bb0ed8ad0dc96813be39dc72",
        "430d0668727cd0521270a52c962867907d743b34",
        "359c92be50ee3c97aafbc8d31c16e5fbf2e6d022",
    ]
    for i, item in enumerate(libraries):
        base = "python/cpython/blob/v3.8.0/" if i < 4 else "tartley/colorama/blob/0.4.3/"
        assert item["url"].startswith("https://github.com/" + base)
        assert item["wheel"] == (
            {} if i < 4 else dict.fromkeys(["stream-yes", "stream38-yes"], item["sha256"])
        )
        assert len(item["spans"]) == [2, 3, 3, 1, 1, 3][i]
        assert all(
            0 < p["first"] <= p["last"] and re.fullmatch("[a-f0-9]{64}", p["sha256"])
            for p in item["spans"]
        )
    h = read("history")
    citations = read("discussions")
    task, events = sources()
    ref = events[12741 - 1]
    assignment = task["psf__black-1266"]
    assert ref["task"] == assignment["id"] and ref["kind"] == "inline"
    assert assignment["opening_status"] == "changed_input" and not assignment["opening_base"]
    assert assignment["published_base"] == PHASES["before"][0]
    assert assignment["landing"] == PHASES["merged"][0]
    positions = next(b["events"] for b in histories() if b["project"] == "psf/black")
    for p, info in zip([688, 689, 792, 817, 818], PHASES.values()):
        assert positions[p][0] == info[0]
    assert h["release"] == PHASES["release"][0]
    assert h["changes"] == [PHASES[k][0] for k in ("repair", "merged")]
    start = int(datetime.fromisoformat(assignment["opened"]).timestamp())
    assert positions[648][1] < start < positions[649][1] < ref["at"] < positions[650][1]
    assert len(h["prior"]) == 3
    for i, m in zip([648, 649, 688], h["prior"]):
        assert m["rev"] == positions[i][0]
        assert [r["n"] for r in m["tree"]] == ([674, 709] if i < 688 else [735, 770])
        assert all(r["file"] == "black.py" for r in m["tree"])
        assert not m["mentions"]
        assert (
            [r["blame"] for r in m["tree"]]
            == m["changed"][::-1]
            == [positions[j][0] for j in (296, 300)]
        )
    th = citations["thread"]
    assert th["line"] == 797 and th["path"] == "black.py"
    all_messages = citations["sources"]
    assert len({x["url"] for x in all_messages}) == len(all_messages) == 68
    assert Counter(x["group"] for x in all_messages) == dict(
        zip(
            (
                "258issue",
                "258comments",
                "288issue",
                "288pr",
                "1266pr",
                "1664issue",
                "1664comments",
                "1670issue",
                "1670pr",
            ),
            (1, 7, 1, 35, 7, 1, 5, 1, 10),
        )
    )
    for e in all_messages:
        assert e["created"] <= e["updated"] and e["url"].startswith("https://github.com/psf/black/")
        assert re.fullmatch("[0-9a-f]{64}", e["sha"])
        assert all(1 <= i <= e["lines"] for a in e["terms"].values() for i in a)
        if e["group"].startswith(("258", "288")):
            assert e["updated"] < start and not any(
                k in e["terms"] for k in ["detach", "closed", "buffer"]
            )
    (note,) = [r for r in all_messages if r["url"] == ref["url"]]
    assert note["url"].endswith("discussion_r" + str(th["event"]))
    assert (
        note["created"] == ref["at"] and note["sha"] == ref["raw"] and note["updated"] < ref["cut"]
    )
    intro = h["lookup"]["merged"]
    assert th["blob"] == intro[0]["blob"] and th["sha"] == intro[0]["review"]
    assert intro[0]["hits"]["override"] == [797]
    assert [c["hits"]["ci"] for c in intro[-3:]] == [[26], [3], [10]]
    assert intro[4]["hits"]["color"] == [82]
    for key, (rev, f) in PHASES.items():
        rec = h["lookup"][key]
        fields = rec[0]["hits"]
        assert rec[0]["file"] == f and len(fields["detach"]) == 2
        assert bool(fields.get("override")) == (key in {"merged", "release", "pre_fix"})
        assert bool(fields.get("return")) == (key == "repair")
        assert bool(rec[2]["hits"].get("syntax")) == (key in {"before", "merged"})
        assert rec[3]["hits"]["target"]
    return h


def success(value):
    if value == "ok":
        return True
    assert value["closed"] and value["name"] == "ValueError" and value["line"] > 0
    return False


def calls(obs, key):
    has_color = key["stage"] != "before"
    modes = ["DIFF", "COLOR_DIFF"] if has_color else ["DIFF"]
    combos = [(m, s, q) for m in modes for s in ("file", "stdin") for q in (False, True)]
    metrics = []
    for name, control in (("runs", False), ("boundary", True)):
        if name not in obs:
            continue
        seq = obs[name]
        assert [(r["mode"], r["source"], r["instrument"]) for r in seq] == combos * (
            2 if control else 1
        )
        for idx, r in enumerate(seq):
            last = success(r["second"])
            assert r["first"] == "ok" and (last or not success(r["write"]))
            if control:
                assert r["wait"] == (idx >= len(combos))
                assert r["between"] == r["last"] == (not last)
                assert r["final"] == (not success(r["write"]))
                if r["wait"]:
                    assert r["between"] == r["closed"]
                else:
                    assert r["final"] == r["between"]
            if r["instrument"]:
                assert r["diff"] and r["color"] == (r["mode"] == "COLOR_DIFF")
                if control:
                    assert r["both"] == last
            if r["instrument"] or r["mode"] != "DIFF" or r["source"] != "file":
                continue
            metrics.append(int(last))
    return metrics


def summarize():
    history = audit_sources()
    settings = list(trials())
    fingerprints = set()
    seen = {}
    packages = {}
    outcomes = {}
    probes = {}
    table = []
    for name, v in (
        ("black-trials", "3.9.25"),
        ("stream-boundary", "3.9.25"),
        ("stream38-boundary", "3.8.20"),
        ("stream-fixture", "3.9.25"),
        ("stream38-fixture", "3.8.20"),
    ):
        data = rows(name)
        assert len(data) == len(settings) == 40
        before = {}
        for k, x in zip(settings, data):
            assert all(x[key] == z for key, z in k.items())
            stage, action, enabled = k["stage"], k["action"], k["installed"]
            assert x["rev"] == PHASES[stage][0] and x["blob"] == history["lookup"][stage][0]["sha"]
            assert (x["tested"] == x["blob"]) == (action == "observed")
            assert seen.setdefault((stage, action), x["tested"]) == x["tested"]
            assert probes.setdefault(name, x["probe"]) == x["probe"]
            obs = x["obs"]
            assert obs["python"] == v and obs["system"] == "darwin"
            extras = obs["packages"].copy()
            assert (extras.pop("colorama", None) == "0.4.3") == enabled
            assert packages.setdefault(v, extras) == extras
            assert obs["wrapped"] == ({"method": True, "same": True} if enabled else None)
            idx = (v, stage, action, enabled)
            if k["repeat"] == 1:
                before[idx] = obs
            else:
                assert before[idx] == obs
            if name.endswith("fixture"):
                assert obs["outside"]
                assert sorted(obs["original"]) == sorted(obs["collect"])
                counts = obs["calls"]
                assert sum(counts.values()) == len(obs["original"]) - list(
                    obs["original"].values()
                ).count("failure")
                continue
            metrics = calls(obs, k)
            fingerprints.add(x["probe"])
            if "boundary" not in obs:
                continue
            for t in obs["life"]:
                assert t["proxy"] == t["alive"] and not t["after"]
                assert t["final"] == (t["method"] != "real")
                assert t["closed"] == (not t["proxy"] and t["final"])
            assert len(obs["life"]) == (6 if enabled else 3)
            early = v == "3.9.25" and stage in {"before", "merged"}
            assert obs["fixture"] == (
                {"status": "syntax", "line": 149} if early else {"status": "valid"}
            )
            many = obs["many"]
            assert 1 <= many["success"] <= 128
            if many["next"] is not None:
                assert not success(many["next"])
            else:
                assert many["success"] == 128
            outcomes[idx] = dict(
                python=v,
                stage=stage,
                action=action,
                colorama=int(enabled),
                passed_natural=metrics[0],
                passed_collect=metrics[1],
                passed_defer=metrics[2],
                batches=many["success"],
                in_project=Counter(obs["tests"].values()),
            )
        if name.endswith("fixture"):
            for idx, obs in before.items():
                it = outcomes[idx]
                it.update(
                    sibling=Counter(obs["original"].values()),
                    collect=Counter(obs["collect"].values()),
                )
                table.append(it)
    assert len(set(probes.values())) == 3 and len(fingerprints) == 2
    return dict(calls=len(settings) * len(probes), versions=packages, table=table)


if __name__ == "__main__":
    from threads import check

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    summary = summarize()
    check(
        "black-summary.json",
        json.dumps(summary, sort_keys=True, indent=2) + "\n",
        p.parse_args().write,
    )
    print(summary["calls"], "isolated executions in pairs")
