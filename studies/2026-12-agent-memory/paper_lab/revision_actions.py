"""Map CLI acknowledgements to the final proposed text without exporting action logs."""

import argparse
import re
from pathlib import Path

from .commands import events, get, integrity, previous
from .design import plan
from .effects import DEST, data, lines_of
from .history import background
from .score import lines

COMMAND = re.compile(r"m3m[^\w]+(link|update|retire|confirm)\b")
ACK = re.compile(r"\b(m-[0-9a-f]+) proposed\b")
RETIRED = re.compile(r"replaces (m-[0-9a-f]+) \(retired\)")


def capture(root):
    sessions = {r["id"]: r for r in data("sessions") if r["arm"] == "old"}
    histories = {c["id"]: c for c in plan()}
    results = []
    for history in lines_of("implementation-inventory"):
        if history["arm"] != "old":
            continue
        k = history["id"]
        p = previous(root / k / "old")
        digests = integrity(p)["hashes"]
        assert digests["session.json"] == sessions[k]["session_hash"]
        assert digests["after.json"] == history["status"]
        exclude = {text for sites, text in background(histories[k])}
        active = [r for r in get(p / "after.json") if r["reason"] not in exclude]
        expected = history["entries"]
        assert [r["reason"] for r in active] == [e["reason"] for e in expected]
        remap = {
            r["id"]: e["key"]
            for r, e in zip(active, expected, strict=True)
            if e["original"] is None
        }
        assert len(remap) == sum(e["original"] is None for e in expected)
        receipt = get(p / "session.json")
        ack = []
        unconfirmed = []
        for i, x in enumerate(events(receipt), 1):
            if x["tool"] != "Bash":
                continue
            act = x["action"]
            cmd = set(COMMAND.findall(act))
            if not cmd or "--reason" not in act:
                continue
            assert len(cmd) == 1 and cmd <= {"link", "update"} and not x["failed"]
            verb = next(iter(cmd))
            ids = ACK.findall(x["result"])
            old = RETIRED.findall(x["result"])
            if "--replaces" in act:
                assert (
                    old
                    and verb == "link"
                    and len(old) == len(ids)
                    and all(t not in remap for t in old)
                )
                verb = "replace"
            else:
                assert not old
            if not ids:
                unconfirmed.append(i)
            else:
                ack.append(dict(event=i, mode=verb, proposed=[remap.pop(m) for m in ids]))
        assert not remap
        denied = []
        for record in receipt["trace"]:
            if record["kind"] != "result":
                continue
            for d in record.get("permission_denials", []):
                action = d.get("tool_input", {}).get("command", "")
                for name in sorted(set(COMMAND.findall(action))):
                    if "--help" in action and "--reason" not in action:
                        denied.append(name + "-help")
                    elif "--replaces" in action:
                        assert name == "link"
                        denied.append("replace")
                    else:
                        denied.append(name)
        results.append(
            dict(
                id=k,
                session=digests["session.json"],
                status=history["status"],
                ack=ack,
                other=unconfirmed,
                denied=denied,
            )
        )
    assert len(results) == 96
    print(
        len(results),
        "July sessions and",
        sum(len(r["ack"]) for r in results),
        "acknowledging tool returns",
    )
    lines(DEST / "revision-actions.jsonl", results)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    capture(p.parse_args().root.resolve())
