"""Verify the overlapping changes, six views of the reminder and the tag controls."""

import json
import re
from datetime import datetime
from pathlib import Path

PAPER = Path(__file__).resolve().parents[1] / "paper"
R = "internal/resolver/resolver.go"
C = "internal/experimental/registry/client.go"
U = "internal/experimental/registry/util.go"
D = "pkg/downloader/chart_downloader.go"


def read():
    note = json.loads((PAPER / "helm-reminder-source.json").read_text())
    record = json.loads((PAPER / "helm-evidence.json").read_text())
    with (PAPER / "intent-frame.jsonl").open() as f:
        events = [x for x in map(json.loads, f) if x["task"] == "helm__helm-10527"]
    return note, record, {x["event"]: x for x in events}


def sequence(note, record, discussion):
    assert note["url"] == "https://github.com/helm/helm/pull/10521"
    assert note["lineno"] == 12 and note["lines"] == 17
    assert re.fullmatch("[0-9a-f]{64}", note["body_hash"])
    assert note["merged_at"] == note["updated_at"]
    commits = record["revisions"]

    def date(value):
        return int(datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp())

    assert len(commits) == 6
    revisions = []
    for prefix in ["46aa53ad2", "9a7c362dd", "3072ce42d", "ee382eb16", "808a2d190", "390dacae3"]:
        (rev,) = [k for k in commits if k.startswith(prefix)]
        revisions.append(rev)
        assert set(commits[rev]["files"]) == {R, C, U, D}
        assert all(re.fullmatch("[0-9a-f]{64}", s) for s in commits[rev]["files"].values())
    memo, new, base, before, after, final = revisions
    assert memo == note["merge_commit_sha"]
    assert date(note["created_at"]) < commits[new]["authored"] < date(note["merged_at"])
    assert abs(date(note["merged_at"]) - commits[memo]["committed"]) <= 1
    assert commits[memo]["committed"] <= commits[base]["committed"] <= commits[new]["committed"]
    review, hint, report = [discussion[i]["at"] for i in (6100, 6101, 6102)]
    assert commits[new]["committed"] <= review < commits[before]["committed"] < hint
    assert (
        hint
        < commits[after]["committed"]
        < report
        < commits[final]["committed"]
        == discussion[6102]["cut"]
    )
    for k, ending in [(6100, "851065911"), (6101, "783502427"), (6102, "783512109")]:
        assert discussion[k]["url"].endswith(ending)
    for f in [R, C, U, D]:
        assert (commits[before]["files"][f] != commits[after]["files"][f]) == (f == C)
        assert commits[after]["files"][f] == commits[final]["files"][f]
    return before, after


def replies(record):
    assert record["binary"] == "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
    assert len(set(record["mounted"])) == 12 and {R, C, U, D} <= set(record["mounted"])
    hits = record["matches"]
    assert hits["10521"] == [] and hits["10166"] == [C + ":46", U + ":111"]
    assert C + ":50" in hits["underscore"] and len(hits["underscore"]) == 11
    assert "10521" in record["note"] and "Resolve" in record["note"]
    expected = {
        (target, tier)
        for target in (R + ":54-55", R + ":136-142", C + ":41-45")
        for tier in ("proposed", "confirmed")
    }
    for row in record["entries"]:
        expected.remove((row["target"], row["tier"]))
        assert row["prior"] is False
        home = row["target"].split(":")[0]
        assert row["lookup"] == {
            R + ":148": False,
            R + ":58-203": home == R,
            R: home == R,
            C + ":607": False,
            C + ":577-624": False,
            C: home == C,
        }
        assert row["review"] == ([["proposals"]] if row["tier"] == "proposed" else [])
    assert not expected


def runs(probe, before, after):
    assert probe["pins"] == [
        "github.com/Masterminds/semver/v3 v3.1.1",
        "github.com/pkg/errors v0.9.1",
    ]
    assert probe["sums"] == "3d9a455210ba4c8d9e1fe35d9500c31d81bdbd86d4eee6a2493354917bc046e2"
    assert probe["go"] == "go version go1.26.5 darwin/arm64"
    assert set(probe["sources"]) == {before, after} and len(set(probe["sources"].values())) == 2
    plain, encoded, exact = "0.3.0", "0.3.0_build.1", "0.3.0+build.1"
    expected = {
        (rev, n, tags, wanted)
        for rev in (before, after)
        for n in (1, 2)
        for tags in ((plain,), (encoded,), (plain, encoded), (encoded, plain))
        for wanted in (plain, exact)
    }
    for row in probe["runs"]:
        rev, tags, wanted = row["rev"], tuple(row["tags"]), row["request"]
        expected.remove((rev, row["repeat"], tags, wanted))
        listed = [
            exact if tag == encoded else plain for tag in tags if tag == plain or rev == after
        ]
        assert row["listed"] == listed and row["error"] == (not listed)
        assert row["match"] == (wanted if wanted in listed else listed[0] if listed else "")
    assert not expected


def check():
    note, rec, discussion = read()
    revs = sequence(note, rec, discussion)
    runs(rec["probe"], *revs)
    replies(rec)
    print("Helm 10521 and 10527 verified. Six isolated stores, 32 program runs.")


if __name__ == "__main__":
    check()
