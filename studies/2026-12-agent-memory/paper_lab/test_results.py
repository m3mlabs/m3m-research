"""Describe continuity and executable consequences at the level of an earlier repair."""

from collections import Counter
from statistics import median

from .effects import bundle, data, lines_of, write_summary
from .survival import counts, labels


def summary(rows):
    keys = (
        "pass_all",
        "pass_any",
        "scheduled",
        "passing",
        "collected",
        "eligible",
        "protected",
        "reversed",
        "n_triggered",
        "initial_hit",
    )
    return dict(
        n=len(rows),
        destinations=len({r["reader"] for r in rows}),
        median_days=median(float(r["days"]) for r in rows),
        median_intervening=median(int(r["intervening"]) for r in rows),
        source=dict(Counter(r["source_status"] for r in rows)),
        undo=dict(Counter(r["revert_status"] for r in rows)),
        **{k: sum(int(r[k]) for r in rows) for k in keys},
    )


def detail(prefix):
    sample = data(prefix + "survival")
    trials = lines_of(prefix + "reversals")
    assert len(sample) == len(trials) == 318
    cases = {r["id"]: r for r in lines_of("test-schedule")}
    for r, t in zip(sample, trials, strict=True):
        assert (r["id"], r["point"]) == (t["id"], t["point"])
        probe = counts(t["selected"], t["results"])
        assert all(str(v) == r[k] for k, v in probe.items())
        assert all(str(v) == r[k] for k, v in cases[r["id"]].items())
        assert t["rev"] == r["landing" if r["point"] == "then" else "checkout"]
    result = {}
    for name, rows in bundle(sample, lambda r: r["point"]).items():
        assert len(rows) == len({r["id"] for r in rows}) == 159
        by = bundle(rows, lambda r: r["project"])
        result[name] = dict(
            total=summary(rows),
            projects={p: summary(s) for p, s in by.items()},
            without_sympy=summary([r for r in rows if r["project"] != "sympy/sympy"]),
        )
    return result


def guard(rows):
    book = Counter()
    for r in rows:
        if r["selected"]:
            assert len(r["attempts"]) == 3
            assert set.intersection(*(labels(t, "passed") for t in r["attempts"])) == set(
                r["qualified"]
            )
        assert set(r["file_overlap"]) <= set(r["qualified"]) <= set(r["selected"])
        kept = set(r["qualified"])
        pings = {key for key, tests in r["prior"].items() if set(tests) & kept}
        assert pings == set(r["represented"])
        book.update(
            jobs=1,
            earlier=len(r["prior"]),
            retained=len(pings),
            with_earlier=int(bool(r["prior"])),
            with_checks=int(bool(kept)),
            tests=len(r["selected"]),
            qualified=len(kept),
            in_files=len(r["file_overlap"]),
            required=len(r["required_overlap"]),
            extra_jobs=int(bool(kept - set(r["file_overlap"]))),
            jobs_in_files=int(bool(r["file_overlap"])),
            jobs_required=int(bool(r["required_overlap"])),
        )
    return dict(book)


def main():
    a = detail("")
    b = detail("python-")
    existing = lines_of("protected")
    by = bundle(existing, lambda r: r["project"])
    swaps = Counter()
    for r in data("python-survival"):
        if r["point"] == "later":
            swaps[r["strict_eligible"] + r["eligible"]] += 1
    out = dict(
        original=a,
        python=b,
        applicability=dict(swaps),
        field=dict(total=guard(existing), projects={k: guard(v) for k, v in by.items()}),
    )
    print(a["later"]["total"], b["later"]["total"], out["field"]["total"], dict(swaps))
    write_summary("test-results", out)


if __name__ == "__main__":
    main()
