"""Which historic issue comments can be located directly from a summary?"""

import argparse
import collections
import hashlib
import json
import re
from pathlib import Path

from threads import check, compile_rows, rows


def fingerprint(note):
    return hashlib.sha256(note.encode("utf-8")).hexdigest()


def features(note, items):
    # Count an explicit numeric token, including fragments of links. Dates
    # and shared timestamps have deliberately been left to the separate audit.
    tokens = set(re.findall(r"[0-9]{7,}", note))
    ids = [i for i, item in enumerate(items, 1) if item["url"].split("-")[-1] in tokens]
    assert len(ids) == len(set(ids))
    return dict(ids=ids, words=len(note.split()))


def extract(private):
    for entry, record in zip(rows("thread-inputs"), rows("thread-notes")):
        i = entry["number"]
        p = private / f"{i:03d}.handoff.json"
        handoff = json.loads(p.read_text(encoding="utf-8"))
        note = handoff["note"]
        assert handoff["id"] == entry["id"] == record["id"]
        assert fingerprint(note) == record["digest"]
        yield dict(number=i, hash=record["digest"], **features(note, entry["comments"]))


def summarize(table):
    groups = collections.defaultdict(collections.Counter)
    notes = rows("thread-notes")
    items = rows("thread-inputs")
    available = rows("thread-text")
    labels = compile_rows("transmit", False)
    assert len(table) == len(labels) == len(available) == 114
    for i, f in enumerate(table):
        info, ref, short, rating = items[i], notes[i], available[i], labels[i]
        assert info["id"] == short["id"] == ref["id"] == rating["id"]
        assert i + 1 == f["number"] == ref["number"]
        assert f["hash"] == ref["digest"] == short["hash"]
        assert (f["words"] == 0) == ref["skipped"]
        if not short["omitted"] or ref["skipped"]:
            assert fingerprint(short["text"]) == f["hash"]
            assert all(f[k] == v for k, v in features(short["text"], info["comments"]).items())
        ids = f["ids"]
        assert ids == sorted(set(ids)) and all(0 < j <= len(info["comments"]) for j in ids)
        urls = {info["comments"][j - 1]["url"] for j in ids}
        step = rating["class_"]
        keys = ["all", step, "assessment/" + rating["check"], "coverage/" + rating["note"]]
        if rating["note"] != "na":
            keys.append("point")
        if step == "choice" and rating["check"] == "required":
            keys.append("enforced_choice")
        for name in keys:
            g = groups[name]
            g.update(
                n=1,
                wrote=int(bool(f["words"])),
                over120=int(f["words"] > 120),
                linked=int(bool(rating["citation"])),
                exact=int(bool(ids)),
                matched=int(rating["target_ref"] in urls),
                stated=int(rating["note"] == "stated"),
                clear_exact=int(rating["note"] == "stated" and rating["target_ref"] in urls),
                all_ids=len(ids),
            )
    return groups


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--private", type=Path, help="Check all notes in the private thread directory")
    cli.add_argument("--write", action="store_true")
    args = cli.parse_args()
    assert not args.write or args.private
    examples = [{"url": "https://example.com/a-b#issuecomment-12345678"}]
    assert features("2025-10-10 123456789", examples)["ids"] == []
    assert features("cc #12345678 and 12345678", examples)["ids"] == [1]
    if args.private:
        data = list(extract(args.private))
        check(
            "thread-references.jsonl",
            "".join(json.dumps(x, sort_keys=True) + "\n" for x in data),
            args.write,
        )
    result = summarize(rows("thread-references"))
    check(
        "references-results.json", json.dumps(result, indent=2, sort_keys=True) + "\n", args.write
    )
    for name in ("all", "point", "enforced_choice"):
        print(name, dict(result[name]))
