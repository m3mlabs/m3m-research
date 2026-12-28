"""Match the selected historical discussions, programs and repeated execution receipts."""

import ast
import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def settings(name):
    if name == "lintr":
        return
    for phase in ("base", "end"):
        for toggle in [0, 1] if name == "sympy" else [0]:
            for backend in ["python", "gmpy"] if name == "sympy" else [""]:
                for trace in [0, 1] if backend == "gmpy" else [0]:
                    for repeat in [1, 2]:
                        yield dict(
                            phase=phase, toggle=toggle, backend=backend, trace=trace, repeat=repeat
                        )


def samples():
    sy = [
        "13cd2008b23917537a81aa5536cf3b1ecfb118e3",
        "374435181a108844f304127627a4d0ce480bd0fd",
        "7443aa9ac01383d9f6c3fe7db49f65e302d074f5",
    ]
    at = "97a02470e8486fc043e4deab2f5bb5e4f4d056c5"
    cl = "cb29f88dfa01808d121d658e5368335364fc464b"
    li = "b48702b6016fa55db457801e54ffce355dad04f2"
    sf = "sympy/polys/fields.py"
    af = "src/attr/_make.py"
    cf = "src/click/_termui_impl.py"
    lf = "tests/testthat/test-expect_lint.R"
    return {
        "sympy__sympy-14031": dict(
            name="sympy",
            events=[25926, 25929, 25930, 25931],
            earlier=sy,
            file=sf,
            lines=[
                (sy[0], sf, 109, 109),
                (sy[1], sf, 217, 218),
                (sy[2], sf, 222, 230),
                ("base", sf, 222, 230),
                ("end", sf, 222, 230),
                ("end", "sympy/integrals/tests/test_integrals.py", 1266, 1268),
                ("end", "sympy/polys/domains/gmpyintegerring.py", 79, 81),
            ],
        ),
        "python-attrs__attrs-663": dict(
            name="attrs",
            events=[20152, 20153, 20154],
            earlier=[at],
            file=af,
            lines=[
                (at, "tests/test_dark_magic.py", 223, 231),
                (at, "CHANGELOG.rst", 37, 37),
                ("base", "CHANGELOG.rst", 451, 451),
                ("base", "tests/test_functional.py", 325, 333),
                ("base", af, 588, 588),
                ("end", "tests/test_functional.py", 324, 332),
                ("end", af, 1117, 1117),
                ("end", af, 1243, 1243),
            ],
        ),
        "pallets__click-1803": dict(
            name="click",
            events=[11197, 11200, 11201],
            earlier=[cl],
            file=cf,
            lines=[
                (cl, "click/_termui_impl.py", 93, 93),
                (cl, "click/_termui_impl.py", 232, 232),
                ("base", cf, 105, 105),
                ("base", cf, 266, 266),
                ("end", cf, 262, 262),
                ("base", "tests/test_termui.py", 289, 295),
                ("end", "tests/test_termui.py", 277, 283),
            ],
        ),
        "jimhester__lintr-928": dict(
            name="lintr",
            events=[9300, 9313, 9315, 9318],
            earlier=[li],
            file=lf,
            lines=[
                (li, lf, 31, 31),
                ("base", lf, 28, 28),
                ("parent", lf, 28, 28),
                ("end", lf, 28, 28),
            ],
        ),
    }


def read(name):
    return list(
        map(
            json.loads,
            (ROOT / "paper" / (name + ".jsonl")).read_text(encoding="utf-8").splitlines(),
        )
    )


def check_files():
    cases = samples()
    with (ROOT / "results/replay.csv").open(encoding="utf-8") as f:
        tasks = {r["id"]: r for r in csv.DictReader(f)}
    refs = {r["event"]: r for r in read("intent-frame")}
    inventory = read("intent-sources")
    assert [r["task"] for r in inventory] == list(cases)
    result = {}
    for row in inventory:
        task = row["task"]
        item = tasks[task]
        spec = cases[task]
        assert row["events"] == spec["events"]
        assert all(refs[i]["task"] == task for i in row["events"])
        assert item["opening_base"] == row["opening"] and item["landing"] == row["integrated"]
        assert (row["parent"] == row["opening"]) == (spec["name"] != "lintr")
        assert row["ancestors"] == spec["earlier"]
        assert len(row["earlier_dates"]) == len(row["earlier_messages"]) == len(spec["earlier"])
        assert all(re.fullmatch("[a-f0-9]{64}", v) for v in row["earlier_messages"])
        assert max(row["earlier_dates"]) < min(refs[i]["at"] for i in row["events"])
        assert len(spec["lines"]) == len(row["documents"])
        for part, (stage, file, a, b) in zip(row["documents"], spec["lines"]):
            rev = dict(base=row["opening"], end=row["integrated"], parent=row["parent"]).get(
                stage, stage
            )
            assert part["commit"] == rev and part["file"] == file
            assert part["first"] == a and part["last"] == b
            assert re.fullmatch("[a-f0-9]{40}", part["blob"])
            assert all(re.fullmatch("[a-f0-9]{64}", part[k]) for k in ("sha", "selected"))
            key = (task, stage, file)
            assert result.setdefault(key, (rev, part["sha"])) == (rev, part["sha"])
        if spec["name"] == "lintr":
            assert len({part["selected"] for part in row["documents"][:3]}) == 1
            assert row["documents"][2]["sha"] == row["documents"][1]["sha"]
            assert row["documents"][2]["selected"] != row["documents"][3]["selected"]
    return result


def program():
    code = ast.parse((ROOT / "paper_lab/intent_cases.py").read_text(encoding="utf-8"))
    (source,) = [
        ast.literal_eval(x.value)
        for x in code.body
        if isinstance(x, ast.Assign) and x.targets[0].id == "PROGRAM"
    ]
    return hashlib.sha256(source.encode()).hexdigest()


def categorical(value):
    if "gcd" not in value:
        return value
    return dict(value, gcd=sorted(value["gcd"]))


def verify():
    files = check_files()
    digest = program()
    data = read("intent-cases")
    expected = [
        (task, case, job) for task, case in samples().items() for job in settings(case["name"])
    ]
    assert len(data) == len(expected) == 32
    paired = {}
    untraced = {}
    edits = {}
    for row, (task, case, job) in zip(data, expected):
        assert row["task"] == task and row["name"] == case["name"] and row["probe"] == digest
        assert all(row[k] == v for k, v in job.items())
        phase = job["phase"]
        planned = files[task, phase, case["file"]]
        assert (row["rev"], row["blob"]) == planned
        assert bool(job["toggle"]) == (row["blob"] != row["tested"])
        assert re.fullmatch("[a-f0-9]{64}", row["tested"])
        key = (task, phase, job["toggle"])
        assert edits.setdefault(key, row["tested"]) == row["tested"]
        answer = row["result"]
        assert answer["version"] == "3.9.25"
        group = (key, job["backend"], job["trace"])
        if job["repeat"] == 1:
            assert group not in paired
            paired[group] = answer
        else:
            assert categorical(answer) == categorical(paired[group])
            if answer != paired[group]:
                print("Different call totals", group, paired[group]["gcd"], answer["gcd"])
        if case["name"] == "sympy":
            assert answer["gmpy"] == "2.1.5" and answer["mpmath"] == "1.3.0"
            assert answer["backend"] == job["backend"]
            trace = answer["gcd"]
            assert bool(job["trace"]) == bool(trace)
            obs = {k: v for k, v in answer.items() if k != "gcd"}
            assert untraced.setdefault(group[:2], obs) == obs
            if phase == "base":
                assert answer["result"] == "CoercionFailed" and answer["function"] == "convert"
            elif job["toggle"] and job["backend"] == "gmpy":
                assert answer["result"] == "TypeError" and answer["line"] == 81
                assert answer["file"] == "gmpyintegerring.py" and answer["function"] == "gcd"
                if trace:
                    assert trace.get("Integer Integer") == 1 and trace["mpz mpz"] > 0
            else:
                assert answer["result"] == "pass"
                if trace:
                    assert set(trace) == {"mpz mpz"} and trace["mpz mpz"] > 0
        elif case["name"] == "attrs":
            assert answer["final"] == [1, 2] and answer["x"] == answer["y"] == "frozen"
        else:
            assert answer["zero"] == answer["complete"] == (phase == "end")
            assert (answer["initial"] > 0) == answer["zero"]
    assert len(set(edits.values())) == len(edits) == 8
    print("Checked", len(files), "source versions and", len(paired), "pairs of executions.")


if __name__ == "__main__":
    verify()
