"""Check the masked first and duplicate readings before connecting to the dated stores."""

import argparse
import json

if __package__:
    from .advance_frame import frame
    from .citation_labels import labelled, summarize
else:
    from advance_frame import frame
    from citation_labels import labelled, summarize


def late(data):
    assert len(data[3]) == 653
    return labelled(data[3], "late", "latecheck")


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    rated = late(frame())
    emit_table("advance-readings", rated, a.write)
    result = summarize(rated)
    check("advance-labels.json", json.dumps(result, sort_keys=True, indent=2) + "\n", a.write)
    print(result["all"], result["reuse"])
    print({k: v["agreed"] for k, v in result["repeat"].items()})
