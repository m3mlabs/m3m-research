"""Compare repairs without treating random samples or reused calls as new tasks."""

import argparse
from collections import Counter
from statistics import mean, median

from .effects import DEST, bundle, costs, data, operational, totals, write_summary
from .score import table
from .statistics import contrast, exact

PATCH = [("summary", "archive"), ("summary", "source"), ("source", "archive")]
FIELD = [("inherited", "reset")]


def paths(rows):
    tested = [r for r in rows if r["patch"]]
    actual = [r for r in rows if not r["reuse"]]
    scores = Counter(r["status"] for r in rows)
    calls = dict(
        allocated=len(rows),
        visible=sum(int(r["visible"]) for r in rows),
        patched=len(tested),
        resolved=sum(int(r["resolved"]) for r in rows),
        twice=sum(int(r["double"]) for r in rows),
        rerun=sum(bool(r.get("repeated")) for r in rows),
        changed=sum(int(r["disagree"]) for r in rows),
        unclear=sum(int(r["unclear"]) for r in rows),
        status=dict(scores),
        no_visible_cap=sum(
            r.get("finish") == "token_cap" and not int(r["visible"]) for r in actual
        ),
        finishes=dict(Counter(r.get("finish", "native") for r in actual)),
        parse_error=dict(Counter(r["error"] for r in rows if r["status"] == "parse")),
        runtime_error=dict(Counter(r["error"] for r in rows if r["status"] == "runtime")),
        paid_calls=operational(actual),
        as_deployed=totals(rows),
    )
    if "before_count" in rows[0]:
        extra = {
            k: dict(total=sum(int(r[k]) for r in rows), any=sum(bool(int(r[k])) for r in rows))
            for k in (
                "historical_failures",
                "outside_suite",
                "other",
                "archive_named",
                "archive_prior",
                "before_count",
                "before_full",
                "before_trace",
                "before_search",
                "before_explicit",
                "before_read",
                "distinct",
                "history_calls",
                "retained",
                "conservative",
            )
        }
        calls.update(field=extra)
    return calls


def unit(case, treatment, comparator):
    groups = bundle(case, lambda r: r["arm"])
    a, b = (sorted(groups[arm], key=lambda r: int(r["copy"])) for arm in (treatment, comparator))
    assert [r["copy"] for r in a] == [r["copy"] for r in b]
    assert len(a) == len(set(r["copy"] for r in a))
    amount = len(a)

    def score(rows, field):
        return mean(int(r[field]) for r in rows)

    def val(rows, feature):
        return mean(int(bool(r[feature])) for r in rows)

    def pair(field):
        return score(a, field), score(b, field)

    result = {f: pair(f) for f in ("resolved", "double", "visible")}
    result["patched"] = val(a, "patch"), val(b, "patch")
    for k in ("retained", "conservative"):
        if k in a[0]:
            result[k] = pair(k)
    for x, y in zip(a, b, strict=True):
        assert x["model"] == y["model"] and x.get("seed") == y.get("seed")
    # Equal answers of unknown quality cancel across arms and copies of a task.
    weights = Counter()
    for group, sign in ((a, 1), (b, -1)):
        for r in group:
            if int(r["unclear"]):
                assert r["patch"]
                weights[r["patch"]] += sign
    fixed = mean(int(r["resolved"]) if not int(r["unclear"]) else 0 for r in a)
    fixed -= mean(int(r["resolved"]) if not int(r["unclear"]) else 0 for r in b)
    lo = fixed + sum(min(0, k) for k in weights.values()) / amount
    hi = fixed + sum(max(0, k) for k in weights.values()) / amount
    x, y = result["resolved"]
    assert lo - 1e-10 <= x - y <= hi + 1e-10
    extra = dict(
        unknown_min=lo,
        unknown_max=hi,
        same_input=mean(int(r["request"] == s["request"]) for r, s in zip(a, b, strict=True))
        if "request" in a[0]
        else int(not int(a[0]["eligible"])),
        same_patch=mean(
            int(bool(r["patch"]) and r["patch"] == s["patch"]) for r, s in zip(a, b, strict=True)
        ),
        changed_patch=mean(int(r["patch"] != s["patch"]) for r, s in zip(a, b, strict=True)),
    )

    # Keep token means exact across seeds. No conversion to aggregate billing.
    def cost(x):
        return {k: sum(int(r[k]) for r in x) for k in ("input", "write", "read", "output")}

    return result, extra, (cost(a), cost(b))


def family(jobs, meta, field, left, right, alpha):
    out = []
    accounting = []
    metrics = {}
    for key, records in jobs.items():
        effects, info, expense = unit(records, left, right)
        accounting.append(expense)
        for name, item in effects.items():
            metrics.setdefault(name, []).append(item)
        x, y = effects["resolved"]
        out.append(
            dict(
                id=key,
                treatment=left,
                comparator=right,
                treatment_score=x,
                comparator_score=y,
                delta=x - y,
                **info,
                **meta[key],
            )
        )
    cases = len(out)
    groups = [r["project"] for r in out]
    result = {
        key: contrast(v, alpha if key == "resolved" else 0.05, groups=groups)
        for key, v in metrics.items()
    }
    result["bounds"] = {k: mean(r[k] for r in out) for k in ("unknown_min", "unknown_max")}
    result["mechanism"] = {
        k: mean(r[k] for r in out) for k in ("same_input", "same_patch", "changed_patch")
    }
    result["per_task_all_copies"] = costs(accounting)
    descriptors = ["project", "queue", "applicable", "first_control"]
    if field:
        descriptors.extend(["traceable", "with_mem", "exercises_other_tests"])
    else:
        descriptors.extend(["directly_modified", "support", "transfer", "abstain"])
    for label in descriptors:
        subsets = {}
        splits = bundle(list(range(cases)), lambda j: out[j][label])
        for cat, ids in splits.items():
            if len(ids) > 1:
                sub = contrast([metrics["resolved"][i] for i in ids], 0.05)
            else:
                x, y = metrics["resolved"][ids[0]]
                sub = dict(
                    n=1,
                    mean=x - y,
                    treatment=x,
                    comparator=y,
                    gained=int(x > y),
                    lost=int(x < y),
                    tied=int(x == y),
                )
            subsets[str(cat)] = sub
        result[label] = subsets
    rest = [j for j, r in enumerate(out) if r["project"] != "sympy/sympy"]
    result["without_sympy"] = (
        contrast([metrics["resolved"][i] for i in rest], alpha) if len(rest) > 1 else None
    )
    return result, out


def analyze(panel):
    field = panel == "field"
    all_rows = data(panel + "-repairs")
    attempts = [r for r in all_rows if not r["reuse"]]
    tasks = bundle(all_rows, lambda r: r["id"])
    arms = bundle(all_rows, lambda r: r["arm"])
    copies = 2 if panel == "local" else 1
    assert set(arms) == ({"inherited", "reset"} if field else {"archive", "source", "summary"})
    assert len(tasks) == (59 if field else 167)
    for k, v in tasks.items():
        assert len(v) == len(arms) * copies
        assert len({(r["arm"], r["copy"]) for r in v}) == len(v)
    meta = {
        x["id"]: {k: x[k] for k in ("project", "queue", "applicable", "directly_modified")}
        for x in data("windows")
    }
    for r in data("public-controls"):
        if r["attempt"] == "0":
            meta[r["id"]]["first_control"] = int(r["status"] == "reproduced")
    if field:
        known = {r["id"]: r for r in data("retained") if r["arm"] == "reset"}
        for key, case in tasks.items():
            h = case[0]
            earlier = known[key]
            meta[key].update(
                traceable=h["traceable"],
                with_mem=int(bool(int(h["eligible"]))),
                exercises_other_tests=int(int(earlier["protected"]) > int(earlier["overlapping"])),
            )
    else:
        for r in data("note-review"):
            meta[r["id"]].update(
                transfer=r["transfer"], support=r["support"], abstain=int(r["support"] == "empty")
            )
    stats = {}
    detail = []
    for n, (a, b) in enumerate(FIELD if field else PATCH):
        label = a + "_vs_" + b
        stats[label], rows = family(
            tasks, meta, field, a, b, 0.025 if not field and n < 2 else 0.05
        )
        detail.extend(rows)
        m = stats[label]["resolved"]
        print(label, m["n"], *(round(m[k], 5) for k in ("mean", "lower", "upper", "sign_flip")))
    unique = {}
    for r in all_rows:
        if r["patch"]:
            sig = r["id"], r["patch"]
            grade = tuple(r[k] for k in ("resolved", "unclear", "disagree", "repeated"))
            if sig in unique and not field:
                assert unique[sig] == grade
            unique[sig] = grade
    checks = dict(
        n=len(unique),
        second=sum(bool(r[-1]) for r in unique.values()),
        changes=sum(int(r[-2]) for r in unique.values()),
    )
    result = dict(
        questions=stats,
        arms={k: paths(rows) for k, rows in arms.items()},
        actual=totals(attempts),
        tasks=len(tasks),
        copies=copies,
        distinct=checks,
    )
    if not field:
        w = data("authors")
        result.update(
            authors=dict(
                **totals(w),
                abstentions=sum(int(r["abstained"]) for r in w),
                median_words=median(int(r["words"]) for r in w),
                above_100=sum(int(r["words"]) > 100 for r in w),
            )
        )
    if field:
        eligible = [r for r in arms["inherited"] if int(r["eligible"])]
        shown = sum(int(r["before_count"]) > 0 for r in eligible)
        result.update(
            reach=dict(
                opportunities=len(eligible), shown=shown, judged_by_task=exact(shown, len(eligible))
            )
        )
    table(DEST / (panel + "-effects.csv"), detail)
    write_summary(panel + "-results", result)


def check():
    def row(arm, i, sig, quality, unknown):
        return dict(
            arm=arm,
            copy=str(i),
            patch=sig,
            resolved=quality,
            unclear=unknown,
            request="sample",
            model="test",
            double=quality,
            visible=1,
            input=1,
            write=0,
            read=0,
            output=1,
            seed=890 + i,
        )

    a, b = "yes", "no"
    rows = [row(a, 0, "s", 0, 1), row(a, 1, "t", 1, 0), row(b, 0, "", 0, 0), row(b, 1, "s", 0, 1)]
    obs, info, expense = unit(rows, a, b)
    assert obs["resolved"] == (0.5, 0) and info["unknown_min"] == info["unknown_max"] == 0.5
    rows[3] = row(b, 1, "d", 0, 1)
    assert unit(rows, a, b)[1]["unknown_min"] == 0 and unit(rows, a, b)[1]["unknown_max"] == 1
    assert expense[0]["input"] == 2
    jobs = {str(j): rows for j in range(20)}
    meta = {
        k: dict(
            project="abc",
            queue=1,
            applicable=1,
            first_control=1,
            directly_modified=0,
            support="grounded",
            transfer="restates",
            abstain=0,
        )
        for k in jobs
    }
    summary, _ = family(jobs, meta, False, a, b, 0.025)
    assert summary["resolved"]["mean"] == 0.5 and summary["resolved"]["n"] == 20


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("panel", choices=["local", "direct", "strong", "field", "check"])
    value = p.parse_args().panel
    check() if value == "check" else analyze(value)
