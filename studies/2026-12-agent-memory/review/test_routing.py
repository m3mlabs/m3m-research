"""Compare feasible lists of earlier tests with the exact-selector intervention."""

import argparse
import csv
import io
import json
from collections import Counter, defaultdict

from routing_frame import verify
from threads import check


def reduce_name(selector):
    return selector.partition("[")[0]


def evaluate(r, project, policy, picks, old, names, pairs, origins):
    k, n = r["id"], r["undo"]
    under = pairs[k, n] if n else {}
    candidates = {x for x in r["eligible"] if old[x]["landing"] in picks}
    file_paths, functions = set(), set()
    errors = 0
    for head in picks:
        for detail in origins[project, head]:
            file = detail["path"]
            file_paths.add(file)
            errors += detail["status"] not in ("deleted", "parsed")
            for fn, *_ in detail["functions"]:
                functions.add(file + "::" + fn)
    exact = {names[x] for x in candidates}
    present = [x for x in r["eligible"] if names[x].split("::")[0] in file_paths]
    seen = [x for x in r["eligible"] if reduce_name(names[x]) in functions]
    assert len(exact) == len(candidates) and set(seen) <= set(present)
    return dict(
        id=k,
        project=project,
        variant=r["variant"],
        undo=n,
        policy=policy,
        changes=len(picks),
        eligible=len(r["eligible"]),
        files=len(file_paths),
        functions=len(functions),
        errors=int(errors),
        selectors=len(exact),
        selected_file=sum(pairs[k, x]["selected_file"] for x in candidates),
        outside=sum(not pairs[k, x]["selected_file"] for x in candidates),
        seen_files=len(present),
        seen_names=len(seen),
        target_file=int(n in present),
        target_function=int(n in seen),
        target_index=int(n in candidates),
        target_detected=int(n in candidates and under["detected"]),
        lost=under.get("lost", 0),
        missed=under.get("missed", 0),
    )


def summarize(rows):
    n = len(rows)
    directions = (
        "changes",
        "files",
        "functions",
        "errors",
        "selectors",
        "selected_file",
        "outside",
        "seen_files",
        "seen_names",
        "target_file",
        "target_function",
        "target_index",
        "target_detected",
    )
    totals = {field: sum(r[field] for r in rows) for field in directions}
    scopes = {}
    for label in ["target_file", "target_function", "target_detected"]:
        picked = [r for r in rows if r[label]]
        split = Counter(r["undo"] for r in picked)
        scopes[label] = dict(
            choices=len(split),
            jobs=len({r["id"] for r in picked}),
            projects=len({r["project"] for r in picked}),
            by_choice=dict(sorted(split.items())),
        )
    return dict(
        n=n,
        **totals,
        scope=scopes,
        with_checks=sum(bool(r["selectors"]) for r in rows),
        with_others=sum(bool(r["outside"]) for r in rows),
        with_functions=sum(bool(r["functions"]) for r in rows),
        jobs=len({r["id"] for r in rows}),
        choices=len({r["undo"] for r in rows if r["undo"]}),
        projects=len({r["project"] for r in rows}),
    )


def build(panel, pairs, names, old, origins, write):
    groups = defaultdict(lambda: defaultdict(list))
    seq = []
    # Post hoc audit of the frame admitted to the artificial intervention.
    funnel = defaultdict(Counter)
    for r, repo, candidate in panel:
        code = r["undo"]
        labels = r["panels"].copy()
        if "control" in labels:
            for x in r["eligible"]:
                t = pairs[r["id"], x]
                key = "pending" if x in r["pending"]["installed"] else "quiet"
                reason = (
                    "unavailable"
                    if not t["undo"]
                    else "conflict"
                    if t["undo"] == "patch_conflict"
                    else "lost"
                    if t["lost"]
                    else "preserved"
                )
                funnel[key][reason] += 1
        if code:
            job = pairs[r["id"], code]
            if job["lost"]:
                labels += ["lost", "explicit" if job["undo"] == "fail" else "exception"]
                labels.append("lost_sympy" if repo == "sympy/sympy" else "lost_other")
            if job["missed"]:
                labels += ["missed", "missed_sympy" if repo == "sympy/sympy" else "missed_other"]
        for policy, picks in candidate.items():
            row = evaluate(r, repo, policy, picks, old, names, pairs, origins)
            for key in labels:
                groups[key][policy].append(row)
            seq.append(dict(**row, panels=" ".join(labels)))
    summary = {name: {k: summarize(v) for k, v in part.items()} for name, part in groups.items()}
    assert {k: v["all"]["n"] for k, v in summary.items()} == dict(
        control=121,
        submission=370,
        undo=216,
        lost=211,
        missed=200,
        explicit=190,
        exception=21,
        missed_sympy=174,
        missed_other=26,
        lost_sympy=182,
        lost_other=29,
    )
    assert summary["lost"]["all"]["target_detected"] == 211
    assert summary["missed"]["all"]["target_detected"] == 200
    assert summary["control"]["all"]["selectors"] == 440
    assert summary["submission"]["all"]["selectors"] == 1358
    for name in ["missed", "lost"]:
        for field in ("target_file", "target_function", "target_detected"):

            def value(key):
                return summary[name][key][field]

            assert value("search_m3m") >= max(value("search"), value("m3m"))
            assert value("all_git_m3m") >= max(value("all_git"), value("m3m"))
        v = summary[name]
        assert v["search_m3m"]["target_detected"] + v["common"]["target_detected"] == (
            v["search"]["target_detected"] + v["m3m"]["target_detected"]
        )
    observations = dict(
        distinct=len(panel),
        eligibility=dict(funnel),
        commits=len(origins),
        tests=Counter(t["status"] for detail in origins.values() for t in detail),
        drift_mismatch=sum(r["pending"]["installed"] != r["pending"]["study"] for r, *_ in panel),
        review_mismatch=sum(r["alerts"]["installed"] != r["alerts"]["study"] for r, *_ in panel),
        unresolved=sum(bool(t["unresolved"]) for r, *_ in panel for t in r["alerts"]["installed"]),
        unchanged=sum(t["unchanged"] for r, *_ in panel for t in r["alerts"]["installed"]),
    )
    stream = io.StringIO()
    w = csv.DictWriter(stream, list(seq[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(seq)
    check("test-routing.csv", stream.getvalue(), write)
    result = dict(audit=observations, groups=summary)
    check("test-routing.json", json.dumps(result, sort_keys=True, indent=2) + "\n", write)
    print(observations)
    print("Policy     hidden cases, file, function, exact    checks on solutions, submissions")
    for k, v in summary["missed"].items():
        print(
            k,
            v["n"],
            v["target_file"],
            v["target_function"],
            v["target_detected"],
            summary["control"][k]["selectors"],
            summary["submission"][k]["selectors"],
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    build(*verify(), parser.parse_args().write)
