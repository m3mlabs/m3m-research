"""Check two xarray comment histories, isolated behavior and warnings at each revision."""

import argparse
import csv
import io
import json
import re
from collections import Counter

if __package__:
    from .intent import PAPER, sources
    from .move_results import side
    from .move_sample import BINARY, TEXT
    from .threads import check, rows
else:
    from intent import PAPER, sources
    from move_results import side
    from move_sample import BINARY, TEXT
    from threads import check, rows

ORDER = {
    "align": "initial to_merge_base to_merge back_base back released before refactor opening repair next tip",
    "zarr": "broken chunk touch_base touch split_base split compact_base compact both modern tip",
}
PLANT = {"align": ("initial", "before", "repair"), "zarr": ("chunk", "split", "both")}
CHANGE = set("to_merge back refactor repair chunk touch split compact modern".split())


def history():
    record = json.loads((PAPER / "xr-routes.json").read_text(encoding="utf-8"))
    assert record["binary"] == BINARY and record["text"] == TEXT
    tasks, events = sources()
    for key, number, dates in [
        ("align", 3393, [15215, 15216, 15217, 15218, 15219, 15220, 15221]),
        ("zarr", 8326, [17507, 17510, 17511, 17512, 17513, 17514]),
    ]:
        task = "pydata__xarray-" + str(number)
        for i in dates:
            e = events[i - 1]
            assert e["task"] == task
            if i == 17512:
                assert e["url"].endswith("discussion_r1365311316")
        seq = record[key]["history"]
        assert seq["repair" if key == "align" else "chunk"]["head"] == tasks[task]["landing"]
        prev = None
        assert set(seq) == set(ORDER[key].split())
        for name in ORDER[key].split():
            r = seq[name]
            if prev:
                assert (prev == r["parent"]) == (name in CHANGE) == (r["gap"] == 1)
                assert r["gap"] > 0
            else:
                assert r["gap"] == 0
            prev = r["head"]
            assert r["tree"] == ("embedded" if name in ("tip", "both", "modern") else "checked")
            assert re.fullmatch("[a-f0-9]{40}", prev)
            assert re.fullmatch("[a-f0-9]{64}", r["blob"])
            for field in ("code", "comment"):
                if field == "comment" and name in ("refactor", "opening", "broken"):
                    assert field not in r
                    continue
                for h in ("trimmed", "sha"):
                    assert re.fullmatch("[a-f0-9]{64}", r[field][h])
                assert 1 <= r[field]["start"] <= r[field]["end"]
                o = r[field + "_origin"]
                assert o["line"] > 0 and re.fullmatch("[a-f0-9]{40}", o["head"])
                assert o["path"].startswith("xarray/")
        if key == "align":
            assert seq["opening"]["head"] == tasks[task]["opening_base"]
            assert seq["before"]["code_origin"]["head"] == seq["back"]["head"]
            assert seq["opening"]["gap"] == 8
            assert seq["refactor"]["code"]["trimmed"] == seq["opening"]["code"]["trimmed"]
            assert (
                seq["before"]["code"]["trimmed"]
                == seq["repair"]["code"]["trimmed"]
                == seq["tip"]["code"]["trimmed"]
            )
            assert (
                seq["before"]["issue725"]
                == seq["repair"]["issue725"]
                == seq["tip"]["issue725"]
                == 1
            )
            for label in ("before", "refactor", "opening"):
                assert not seq[label]["test"]
            assert seq["repair"]["test"] == [3050] and seq["tip"]["test"] == [5320]
            assert "unreleased" in seq["repair"]["notes"] and "14 Oct 2019" in seq["next"]["notes"]
        else:
            assert seq["broken"]["head"] == tasks[task]["published_base"]
            assert record[key]["edits"] == [seq[k]["head"] for k in ("modern", "compact", "split")]
            for k, s in seq.items():
                assert s["references"] == int(k != "broken")
                if k != "broken":
                    assert s["wrapper"]
                    assert s["comment"]["end"] - s["comment"]["start"] == 14
                    assert (s["comment"]["trimmed"] == seq["chunk"]["comment"]["trimmed"]) == (
                        k not in ("modern", "tip")
                    )
    return record


def trials(data):
    jobs = rows("xr-probes")
    assert len(jobs) == 76 and [dict(r, repeat=1) for r in jobs[:38]] == jobs[38:]
    assert len(set(j["probe"] for j in jobs)) == 1
    seen = set()
    versions = {}
    counts = Counter()
    for r in jobs[:38]:
        label, edit, fmt, con = (r[k] for k in ("label", "toggle", "fmt", "consolidated"))
        key = "zarr" if fmt else "align"
        hist = data[key]["history"][label]
        assert r["repeat"] == 0 and r["original"] == hist["blob"]
        assert r["rev"] == hist["head"] and r["tree"] == hist["tree"]
        assert edit in (0, 1) and (r["original"] != r["tested"]) == bool(edit)
        assert versions.setdefault(label, r["archive"]) == r["archive"] and r["entries"] > 50
        res = r["result"]
        seen.add((label, edit, fmt, con))
        modern = r["mode"] == "modern"
        assert (res["python"], res["numpy"], res["pandas"]) == (
            ("3.12.14", "2.2.6", "2.3.3") if modern else ("3.9.25", "1.23.5", "1.5.3")
        )
        if key == "align":
            assert r["mode"] == "align" and r["methods"] == jobs[0]["methods"]
            assert r["methods"]["dimension_override"]["start"] == 3050
            assert res["auto_align"] == "pass"
            correct = dict(length=2, values=[0, 1])
            assert res["array"] == correct == res["coordinate"]
            succeeds = (label in ("before", "repair")) != bool(edit)
            if succeeds:
                assert res["slice"] == correct and res["dimension_override"] == "pass"
            else:
                assert res["slice"] == dict(length=3, values=[0, 1, "NaN"])
                assert res["dimension_override"]["error"] == "AssertionError"
            counts["align_pass" if succeeds else "align_pad"] += 1
        else:
            assert res["initial"] == [1, 2, 3, 4]
            if modern:
                assert (res["zarr"], res["numcodecs"]) == ("3.1.3", "0.18.0")
                assert res["store"] == "LocalStore" and res["chunks"] is None
                fail = "AttributeError" if edit else ""
            else:
                assert r["mode"] == "old" and (res["zarr"], res["numcodecs"]) == (
                    "2.16.1",
                    "0.12.1",
                )
                assert res["store"] == ("ConsolidatedMetadataStore" if con else "DirectoryStore")
                assert res["chunks"] == "DirectoryStore"
                fail = "ReadOnlyError" if con and (label == "broken" or edit) else ""
            if fail:
                assert (
                    res["error"] == fail
                    and res["stage"] == "overwrite"
                    and res["stored"] == res["initial"]
                )
                if modern:
                    assert res["line"] == hist["code"]["start"]
                else:
                    assert res["line"] == 2975 and res["function"] == "__setitem__"
            else:
                assert (
                    res["stored"] == [1, 8, 9, 4]
                    and res["stage"] == "verify"
                    and "error" not in res
                )
            counts[fail or ("zarr3_pass" if modern else "zarr2_pass")] += 1
    expected = {(k, i, 0, 0) for k in ("before", "refactor", "opening", "repair") for i in (0, 1)}
    expected.update(
        (k, i, 2, j) for k in ("broken", "chunk") for i in range(1 + (k == "chunk")) for j in (0, 1)
    )
    expected.update(
        (k, i, f, j)
        for k in ("both", "modern", "tip")
        for i in (0, 1)
        for f in (2, 3)
        for j in (0, 1)
    )
    assert len(seen) == 38 and seen == expected
    return counts


def table(key, mode, source):
    stream = iter(source[mode])
    current = {}
    started = False
    for name in ORDER[key].split():
        row = source["history"][name]
        if not started and name not in PLANT[key]:
            continue
        started = True
        if row["tree"] != "checked" and mode == "full":
            assert next(stream) == dict(label=name, blocked=row["tree"])
            continue
        labels = list(current)
        if name in PLANT[key]:
            labels.extend(((name, "code"), (name, "comment")))
        for start, kind in labels:
            v = next(stream)
            assert (v["label"], v["start"], v["kind"]) == (name, start, kind)
            before = current.get((start, kind))
            step = dict(
                topic=key, checkout=mode, label=name, commit=row["head"], start=start, pointer=kind
            )
            if name == start:
                if not v["accepted"]:
                    yield dict(
                        step,
                        action="refused",
                        spot="-",
                        scan="-",
                        review="-",
                        unchanged="-",
                        fresh="-",
                        code="-",
                        comment="-",
                    )
                    continue
                assert v["scan"] is None
            side(v["spot"])
            side(v["scan"])
            pending = bool(v["scan"])
            current[start, kind] = pending
            checked = name in CHANGE and name != start
            assert ("review" in v) == checked
            if checked:
                assert before is not None and v["scan"] == v["after"]
            reviews = v.get("review")
            assert set(v["lookup"]) == ({"code", "comment"} if "comment" in row else {"code"})
            assert all(type(n) is int and n >= 0 for n in v["lookup"].values())
            yield dict(
                step,
                action=("adjusted" if v["adjusted"] else "wrote") if name == start else "read",
                spot=v["spot"]["resolution"],
                scan=int(pending),
                review=int(bool(reviews)) if checked else "-",
                unchanged=int(reviews["unchanged"]) if reviews else "-",
                fresh=int(not before and bool(reviews)) if checked else "-",
                code=v["lookup"]["code"],
                comment=v["lookup"].get("comment", "-"),
            )
    assert not list(stream)


def main(write):
    data = history()
    result = trials(data)
    report = [
        row for key in ORDER for mode in ("full", "sparse") for row in table(key, mode, data[key])
    ]
    for key in ORDER:
        subset = data[key]["sparse"]
        full = [r for r in data[key]["full"] if "blocked" not in r]
        assert all(r in subset for r in full)
    assert len(report) == 136
    out = io.StringIO()
    w = csv.DictWriter(out, fieldnames=list(report[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(report)
    check("xr-warnings.csv", out.getvalue(), write)
    print(result, len(report), "observations")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
