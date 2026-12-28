"""After seeing large lists, give every search the same catalog of prior work."""

import argparse
import csv
import io
import json
from collections import Counter
from statistics import median

from routing_frame import verify
from test_routing import evaluate
from threads import check
from verify import rows

POLICIES = ["lines", "lines_five", "m3m", "lines_common", "path", "search", "search_m3m"]


def audit(write):
    panel, pairs, names, old, origins = verify()
    lookup = {(r["id"], r["variant"], int(r["undo"]), r["policy"]): r for r in rows("test-routing")}
    results = {}
    for group in ("control", "submission", "missed", "lost", "missed_other"):
        sample = []
        for r, repo, methods in panel:
            n = r["undo"]
            if group in r["panels"] or (
                n and pairs[r["id"], n][group.split("_")[0]]
                if group.startswith(("missed", "lost"))
                else False
            ):
                if not group.endswith("_other") or repo != "sympy/sympy":
                    sample.append((r, repo, methods))
        group_out = {}
        results[group] = group_out
        for key in POLICIES:
            for restricted in [False, True]:
                label = key + ("_catalog" if restricted else "")
                items = []
                for r, repo, methods in sample:
                    picks = methods[key]
                    if restricted:
                        picks = picks & methods["all"]
                    v = evaluate(r, repo, key, picks, old, names, pairs, origins)
                    original = lookup[r["id"], r["variant"], r["undo"], key]
                    for f in ("selectors", "target_index", "target_detected"):
                        assert v[f] == int(original[f])
                    for f in ("functions", "errors", "target_file", "target_function", "changes"):
                        assert v[f] <= int(original[f])
                        if not restricted:
                            assert v[f] == int(original[f])
                    items.append(v)
                y = [v["functions"] for v in items]
                counts = Counter(v["functions"] for v in items)
                obj = dict(
                    n=len(items),
                    median=median(y),
                    maximum=max(y),
                    positive=len(y) - counts[0],
                    parse_issues=sum(bool(v["errors"]) for v in items),
                )
                for f in (
                    "changes",
                    "functions",
                    "target_function",
                    "selectors",
                    "target_detected",
                    "outside",
                ):
                    obj[f] = sum(v[f] for v in items)
                group_out[label] = obj
            if key in ("path", "m3m", "lines_common"):
                assert group_out[key] == group_out[key + "_catalog"]
    assert [v["lines"]["n"] for v in results.values()] == [121, 370, 200, 211, 26]
    check("test-curation.json", json.dumps(results, sort_keys=True, indent=2) + "\n", write)
    # Keep the paired list lengths accessible to readers of the local explorer.
    out = io.StringIO()
    writer = None
    for r, repo, policies in panel:
        if not r["undo"]:
            continue
        v = evaluate(
            r,
            repo,
            "lines_catalog",
            policies["lines"] & policies["all"],
            old,
            names,
            pairs,
            origins,
        )
        if writer is None:
            writer = csv.DictWriter(out, list(v), lineterminator="\n")
            writer.writeheader()
        writer.writerow(v)
    check("test-catalog.csv", out.getvalue(), write)
    for method in ["lines", "lines_catalog", "m3m", "path", "lines_common"]:
        print(method, [results[group][method]["functions"] for group in results])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    audit(parser.parse_args().write)
