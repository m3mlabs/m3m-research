"""Walk through complete synthetic inputs with no execution or network access."""

import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def get(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def digest(b):
    return hashlib.sha256(b).hexdigest()


def check():
    materials = get("paper/stimulus.json")
    for name, meta in materials["files"].items():
        data = meta["text"].encode()
        assert meta["bytes"] == len(data) and meta["sha256"] == digest(data), name
    for name, h in materials["control_sha256"].items():
        if not name.startswith("plugin/"):
            assert digest((ROOT / name).read_bytes()) == h, name
    assert materials["local_model"] == get("checkpoint.json")["sha"]
    controls = {c["id"]: c for c in get("paper/controls.json")}
    schedule = get("paper/schedule.json")["assignments"]
    examples = get("paper/example-task.json")
    for lapse, e in zip((False, True), examples):
        c = next(c for c in schedule if c["lapse"] == lapse)
        k = c["id"]
        ctrl = controls[k]
        b = [*e["steps"], e["archive"], e["background"], e["release_prompt"]]
        assert k == e["id"]
        assert (
            e["seal"]
            == ctrl["digest"]
            == digest(json.dumps(b, sort_keys=True, separators=(",", ":")).encode())
        )
        assert len(e["archive"]) == ctrl["items"]
        assert ctrl["hits"] == e["release_top3"]
        assert ctrl["ranks"] == e["release_ranks"]
        assert all(e["archive"][p] in e["release_prompt"] for p in ctrl["hits"])
        assert len(e["approvals"]) == 12
        for a in e["approvals"]:
            available = not (lapse and c["levels"][a["order"]] == "handover")
            assert a["available"] == available
            assert (e["archive"].get(a["path"]) == a["body"]) == available
            if not available:
                assert a["path"] not in e["archive"] and a["body"] not in e["release_prompt"]
            if lapse and a["version"] == 1:
                assert a["body"] in e["november_prompt"]
    assert len(examples) == 2
    return examples, materials


def show(args):
    examples, materials = check()
    if args.view == "check":
        print(
            "Both examples match the frozen inputs and controls. File and model fingerprints agree."
        )
        return
    if args.view == "context":
        print(materials["files"]["context.md"]["text"])
        return
    e = next(e for e in examples if e["id"] == args.job)
    if args.view in ("release", "november"):
        print(e[args.view + "_prompt"] or "Only the expiry sample has an upstream task.")
    if args.view == "approvals":
        for a in e["approvals"]:
            print(a["link"], "in mirror" if a["available"] else "expired", a["path"])
            print(a["body"].strip())
            print("Linked statement", a["text"], "\n")
    if args.view == "files":
        for when, files in zip(("July", "August", "November"), e["steps"]):
            for name, body in files.items():
                print(when, name, body, sep="\n", end="\n\n")
    if args.view == "search":
        if not args.term:
            raise SystemExit("Supply --term with a search string")
        hits = 0
        for path, body in e["archive"].items():
            if args.term.casefold() in (path + "\n" + body).casefold():
                print(path, body, sep="\n")
                hits += 1
        print(hits, "matches in", len(e["archive"]), "release records")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("job", choices=["r004", "r032"], default="r004", nargs="?")
    parser.add_argument(
        "view",
        choices=["check", "context", "release", "november", "approvals", "files", "search"],
        default="check",
        nargs="?",
    )
    parser.add_argument("--term")
    show(parser.parse_args())
