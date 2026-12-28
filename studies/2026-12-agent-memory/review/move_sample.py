"""Rebuild the three samples and deduplicate only identical store experiments."""

import argparse
import json
from collections import Counter, defaultdict

if __package__:
    from .moves import WEEK, records, sha
    from .threads import check
else:
    from moves import WEEK, records, sha
    from threads import check

PANELS = {"early": 383, "exposed": 317, "deletion": 68}
BINARY = "8df3e4ac2658a1f32bfd1593a84cff4a55567207e9828889f36c9f7833fe96a1"
TEXT = "Check whether this behavior still applies. See the code at {base}."


def rank(kind, e):
    terms = [kind, e["project"], e["move"]]
    if kind == "file":
        terms.extend([e["source"], e["destination"]])
    return sha("|".join(terms))


def schedule():
    frame = list(records())
    unique = {}
    for panel, number in PANELS.items():
        mode = "risk" if panel == "exposed" else "early"
        fate = "delete" if panel == "deletion" else "edit"
        choices = defaultdict(list)
        for row in frame:
            if row["fate"] == fate and row[mode] and row["lag"] >= WEEK:
                choices[(row["project"], row["move"])].append(row)
        by_project = defaultdict(list)
        for (name, _), group in choices.items():
            by_project[name].append(min(group, key=lambda r: rank("file", r)))
        count = 0
        for name, jobs in by_project.items():
            for r in sorted(jobs, key=lambda r: rank("queue", r))[:32]:
                candidate = r[mode]
                key = sha("trial|" + rank("file", r) + "|" + str(candidate["start"]))[:16]
                item = {
                    k: v for k, v in r.items() if k not in ("early", "risk", "read", "production")
                }
                item.update(uid=key, site=candidate)
                if key not in unique:
                    unique[key] = dict(**item, panels=[])
                assert all(unique[key][k] == v for k, v in item.items())
                unique[key]["panels"].append(panel)
                count += 1
        assert count == number
    assert Counter(t for r in unique.values() for t in r["panels"]) == PANELS
    return sorted(unique.values(), key=lambda r: (r["project"], r["pos"], r["index"], r["uid"]))


def validate(write=False):
    out = schedule()
    raw = "".join(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n" for r in out)
    check("moves-sample.jsonl", raw, write)
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    batch = validate(a.write)
    print(len(batch), "distinct placements", len({x["project"] for x in batch}), "projects")
    for key in PANELS:
        jobs = [x for x in batch if key in x["panels"]]
        print(
            key,
            len(jobs),
            len({s["project"] for s in jobs}),
            "changed",
            sum(s["site"]["later"] == 0 for s in jobs),
            "exact",
            sum(s["exact"] for s in jobs),
        )
