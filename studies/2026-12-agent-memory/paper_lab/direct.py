"""Secondary local reader. Reuses the sealed public trial inputs and author notes."""

import argparse
import json
import re
from pathlib import Path

from memory_lab.backend import LocalQwen, verify

from .collect import write
from .local import packets
from .packets import clean
from .repair import request


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    folder = a.out.resolve()
    items, queue = packets(folder)
    root = folder / "direct"
    root.mkdir(exist_ok=True)
    original = json.loads((folder / "preflight.json").read_text())
    if verify(a.model) != original["weights"]:
        raise ValueError("Checkpoint mismatch")
    model = LocalQwen(a.model, effort="off")
    if not (root / "preflight.json").exists():
        synthetic = "\n".join(f"{j}|    x[{j}] = data[{j}] * {j}.0" for j in range(1, 211))
        msgs = request(
            dict(payload="Check the factor", archive="", code="File amounts.py\n" + synthetic), ""
        )
        tv = model.compare_prefill(msgs, [])
        write(root / "preflight.json", dict(tv=tv))
    total = 0
    for row in queue:
        if row["copy"] != 0:
            continue
        packet = items[row["id"]]
        author = json.loads((folder / "authors" / (packet["origin"] + ".json")).read_text())
        additions = dict(archive="", source=packet["source"], summary=clean(author["note"]))
        seen = {}
        for arm in row["arms"]:
            target = root / (row["id"] + f".0.{arm}.json")
            extra = additions[arm]
            if target.exists():
                receipt = json.loads(target.read_text())
            elif extra in seen:
                receipt = dict(seen[extra], arm=arm, reuse=seen[extra]["arm"])
                write(target, receipt)
            else:
                msgs = request(packet, extra)
                out, metrics = model.complete(None, msgs, [], row["seed"], 1536)
                if metrics["finish"] == "context_cap":
                    raise ValueError("Check packing")
                visible = (
                    re.sub(r"<think>.*?(?:</think>|$)", "", out, flags=re.S).split("</think>")[-1].strip()
                )
                receipt = dict(
                    id=row["id"],
                    seed=row["seed"],
                    arm=arm,
                    copy=0,
                    reuse=None,
                    visible=visible,
                    metrics=metrics,
                )
                write(target, receipt)
                total += 1
                if total % 10 == 0 or total == 1:
                    print(total, "direct reader attempts in process", flush=True)
            seen[extra] = receipt


if __name__ == "__main__":
    main()
