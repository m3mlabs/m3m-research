"""Explain the three uncollected historical selectors. Keep the measured checks unchanged."""

import argparse
from pathlib import Path

from .after_run import read_body, runner
from .after_selectors import observe
from .effects import DEST, lines_of
from .packets import tag
from .real import population
from .score import lines
from .survival import EXACT, check_env

DETAIL = """
    def pytest_collectreport(self, report):
        if report.outcome != "passed":
            import re
            detail = str(report.longrepr)
            types = sorted(set(re.findall(r'([A-Za-z_]+Error|[A-Za-z_]+Exception)\\b',detail)))
            names = sorted(set(re.findall(r"No module named '([A-Za-z0-9_.]+)'",detail)))
            observed["issues"].append([report.outcome, types, names])
"""
PROBE = (
    EXACT.replace("class Events:", 'observed={"issues":[],"other":[]}\nclass Events:' + DETAIL)
    .replace(
        "        items[:] =",
        """        name=next(iter(selected)).split('::')[-1].split('[')[0]
        observed["other"] = sorted(i.nodeid for i in items
            if i.nodeid.split('::')[-1].split('[')[0]==name)
        observed["total"] = len(items)
        items[:] =""",
    )
    .replace("outcomes=record", "outcomes=record,observed=observed")
)
assert "observed=observed" in PROBE
compile(PROBE, "<collection>", "exec")


def run(parent):
    check_env(parent)
    items = population()
    special = [
        row
        for row in lines_of("after-selector-controls")
        if all(r.get("exit") == 5 for r in row["runs"])
    ]
    assert len(special) == 3 and {r["number"] for r in special} == {7, 56}
    rows = []
    for r in special:
        item = items[r["id"]]
        args = runner(parent, item, r["rev"])
        edits = read_body(parent, r["variant"])
        trials = [observe(args, item, r["selector"], edits, "", program=PROBE) for _ in range(2)]
        assert trials[0] == trials[1]
        assert r["runs"] == [{k: v for k, v in t.items() if k != "observed"} for t in trials]
        print(r["id"], trials[0]["observed"], flush=True)
        rows.append(
            dict(
                id=r["id"],
                number=r["number"],
                variant=r["variant"],
                original=r["program"],
                diagnostic=tag(PROBE),
                runs=trials,
            )
        )
    lines(DEST / "after-collection.jsonl", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    run(p.parse_args().root.resolve())
