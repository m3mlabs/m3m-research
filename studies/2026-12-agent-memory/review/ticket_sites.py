"""Check the extra traces against the ticket grades without replacing any of them."""

from collections import Counter
from pathlib import PurePosixPath

from test_evidence import assess, label, symbols
from ticket_splits import collection, discordant
from verify import records, rows


def inspect(row, expected, item, repair):
    k = row["id"]
    loser = "summary" if expected["winner"] == "archive" else "archive"
    assert (
        row["loser"] == loser and k == expected["id"] and row["number"] == int(expected["number"])
    )
    assert row["patch"] == expected[loser + "_patch"] == repair["patch"]
    ids = (repair["patch"], repair["test1"], repair["test2"])
    (sealed,) = [x for x in item["submissions"] if (x["patch"], x["first"], x["second"]) == ids]
    fresh = row["diagnostic"]
    assert row["matches"] == [fresh == z for z in sealed["trials"]]
    roles = item["roles"]
    initial = next(
        r["before"]
        for r in item["calibration"]
        if assess(roles, r["before"], r["after"])["resolved"]
    )
    result = assess(roles, initial, fresh)
    failed = set()
    for name, pos in row["failed"].items():
        assert "::" in name
        assert not PurePosixPath(name).is_absolute() and ".." not in PurePosixPath(name).parts
        if pos:
            path, line = pos
            assert PurePosixPath(path).name == path and isinstance(line, int) and line > 0
        failed.add(label(k, name))
    statuses = symbols(fresh, len(roles))
    assert failed == {q for q, v in zip(item["names"], statuses) if v == "f"}
    count = Counter(
        attempts=1,
        checks=len(failed),
        both_identical=int(all(row["matches"])),
        grade_match=int(result["status"] == repair["status"]),
    )
    if "isolated" in row:
        assert roles.count("T") == 1 and repair["status"] == "runtime"
        assert all(r.get("error") for r in sealed["trials"])
        subset = row["isolated"]
        nid = label(k, subset["name"])
        i = item["names"].index(nid)
        assert roles[i] == "T"
        assert set(subset["attempts"]) == {"opening", "integrated", "archive", "summary", "source"}
        for name, results in subset["attempts"].items():
            assert len(results) == 2
            for test in results:
                state = symbols(test, 1)
                count[name + "_" + state] += 1
                if name == "opening":
                    assert state == initial["states"][i]
                elif name == "integrated":
                    assert state == "p"
        count["isolated"] += 1
    return count


def main():
    expected = discordant(collection())
    observations = records("ticket-sites")
    items = {r["id"]: r for r in records("test-evidence")}
    all_results = {(r["id"], r["arm"]): r for r in rows("ticket-repairs")}
    assert len(expected) == len(observations) == 13
    totals = Counter()
    for row, exp in zip(observations, expected):
        k = row["id"]
        totals.update(inspect(row, exp, items[k], all_results[k, row["loser"]]))
    assert totals["isolated"] == 1
    print(dict(totals))


if __name__ == "__main__":
    main()
