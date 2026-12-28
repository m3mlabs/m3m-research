"""Check survival across the file move, obsolete test text and the overlapping reviews."""

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAPER = ROOT / "paper"
CMD = "pkg/cmd/repo_update.go"
TEST = "pkg/cmd/repo_update_test.go"


def sequence(revs):
    assert len(set(revs)) == len(revs) and all(re.fullmatch("[0-9a-f]{40}", x) for x in revs)


def flag(t, d, h):
    revs = d["series"]
    sequence(revs)
    tip = json.loads((ROOT / "replay_lab/mirrors.json").read_text())["helm/helm"]["tip"]
    assert len(revs) == 1498 and revs[-1] == tip and revs[0].startswith("991744bd3")
    assert revs[693].startswith("65706a498") and revs[692].startswith("7000db1e")
    rows = d["segments"]
    n = 0
    for i, r in enumerate(rows):
        m = n + r["n"]
        assert n < m and (r["first"], r["last"]) == (revs[n], revs[m - 1])
        assert set(r["blobs"]) == {r["code"], r["test"]}
        assert not i or rows[i - 1]["blobs"] != r["blobs"]
        assert all(re.fullmatch("[0-9a-f]{40}", oid) for oid in r["blobs"].values())
        assert r["code"] == (CMD if n >= 676 else "cmd/helm/repo_update.go")
        assert r["test"] == r["code"][:-3] + "_test.go"
        assert r["exact"] == ((73 if n < 624 else 74) if n < 693 else None)
        assert r["flag"] == int(n < 693) and r["condition"] == (n >= 693)
        assert r["names"] == 2 and len(r["diagnostics"]) == 2
        assert all(len(a) == 1 for a in r["diagnostics"])
        n = m
    assert n == 1498 and rows[8]["first"].startswith("726b2f6f0") and rows[9]["first"] == revs[693]
    assert rows[8]["diagnostics"] == [[219], [236]] and rows[-1]["diagnostics"] == [[176], [182]]
    assert (rows[9]["at"] - rows[0]["at"]) // 86400 == 1306
    assert t[6629]["cut"] == rows[9]["at"] + 1 and t[6629]["url"].endswith("/pull/30699")
    assert (d["tip_date"] - rows[9]["at"]) // 86400 == 639
    assert t[6622]["at"] < rows[0]["at"] < t[6627]["at"] < t[6629]["at"]
    assert d["attribution"] == {
        CMD + ":74": [revs[0]] * 3,
        TEST + ":219": [revs[0]],
        TEST + ":236": [revs[0]],
    }
    assert h["binary"] == "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
    assert len(h["rows"]) == 2
    for i, rec in enumerate(h["rows"]):
        assert rec["target"] == (
            "cmd/helm/repo_update_test.go:221" if i else "cmd/helm/repo_update.go:73-75"
        )
        assert rec["prior"] and rec["seen"] == {CMD + ":76": not i, TEST + ":219": bool(i)}
        assert rec["sections"] == ([["raises"]] if i else [])


def parallel(t, d):
    revs = d["series"]
    sequence(revs)
    assert revs[0] == d["first"] and revs[-1] == d["second"]
    assert revs[0].startswith("e87f81563") and revs[-1].startswith("c3ad0c724")
    assert d["patch"].startswith("3b68afc1c")
    assert len(d["blobs"]) == len(revs) == 50
    assert all(r == d["blobs"][0] for r in d["blobs"][:-1])
    assert all(d["blobs"][-1][p] != oid for p, oid in d["blobs"][0].items())
    assert d["assertions"] == list(range(171, 183))
    a, b = d["at"]
    assert t[7289]["at"] < t[7290]["at"] < t[7294]["at"] < a < t[7297]["at"] < t[7299]["at"] < b
    assert b == t[7302]["cut"] and t[7299]["url"].endswith("/9333#issuecomment-905306959")
    assert (t[7299]["at"] - a) // 86400 == 84


def intervention(history):
    data = json.loads((PAPER / "helm-move.json").read_text())
    source = history["reminder"]
    assert all(data[k] == source[k] for k in ("binary", "text"))
    assert data["versions"] == [history["flag"]["series"][i] for i in (0, 675, 676, 692, 693)]
    narrow, wide = data["cases"]
    assert not narrow["wide"] and wide["wide"]
    assert narrow["runs"] == wide["runs"] and len(wide["runs"]) == 4
    for panel in data["cases"]:
        assert list(panel["inventory"]) == data["versions"]
        assert [r["files"] for r in panel["inventory"].values()] == (
            [1264, 1379, 1380, 1380, 1380] if panel["wide"] else [2] * 5
        )
        assert all(r["omitted_links"] == 4 for r in panel["inventory"].values())
    for n, r in enumerate(wide["runs"]):
        test, refresh = divmod(n, 2)
        original = source["rows"][test]
        assert r["site"] == original["target"] and r["confirm"] == bool(refresh)
        assert r["before"] is None and r["lookup"]
        onset = r["move"]
        old = r["site"].split(":")[0]
        new = TEST if test else CMD
        assert onset == dict(
            resolution="moved",
            path=old,
            found=new,
            drifted=False,
            start=219 if test else 74,
            end=219 if test else 76,
        )
        assert r["post"] == r["prior"] == (None if refresh else onset)
        if refresh:
            assert r["review"] == ([] if test else [dict(sections=["raises"], unchanged=False)])
            assert r["after"] == (
                None
                if test
                else dict(
                    resolution="broken", path=new, found=None, drifted=False, start=None, end=None
                )
            )
        else:
            assert [a["sections"] for a in r["review"]] == original["sections"]
            assert all(a["unchanged"] for a in r["review"])
            if test:
                assert r["after"] == dict(onset, start=186, end=186)
            else:
                assert r["after"] == dict(
                    resolution="missing", path=old, found=None, drifted=False, start=None, end=None
                )


def check():
    with (PAPER / "intent-frame.jsonl").open() as f:
        t = {
            row["event"]: row
            for row in map(json.loads, f)
            if row["task"] in ("helm__helm-30699", "helm__helm-9333")
        }
    data = json.loads((PAPER / "helm-history.json").read_text())
    flag(t, data["flag"], data["reminder"])
    parallel(t, data["parallel"])
    intervention(data)
    print("Verified 1,498 revisions of the flag and 50 around the parallel repair.")


if __name__ == "__main__":
    check()
