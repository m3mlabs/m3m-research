"""Rebuild the reserved latter part of the earlier-period reading order."""

import argparse
import json
import re

if __package__:
    from .citation_frame import build, take
    from .citation_labels import labelled, summarize
    from .verify import records
else:
    from citation_frame import build, take
    from citation_labels import labelled, summarize
    from verify import records


def reserved():
    _, pairs, first, _ = build()
    census = take(pairs, None)
    assert len(census) == 1430 and census[:768] == first
    return [dict(t, index=t["index"] - 768) for t in census[768:]]


def readings():
    assigned = reserved()
    for raw, item in zip(records("reserve-inputs"), assigned):
        for k in ("old_body", "new_body"):
            assert re.fullmatch("[a-f0-9]{64}", raw.pop(k))
        assert raw == item
    assert len(records("reserve-inputs")) == len(assigned) == 662
    return labelled(assigned, "reserve", "reservecheck")


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    new = readings()
    emit_table("reserve-readings", new, a.write)
    results = summarize(new)
    check("reserve-labels.json", json.dumps(results, sort_keys=True, indent=2) + "\n", a.write)
    print(results["all"], results["reuse"], {k: g["agreed"] for k, g in results["repeat"].items()})
