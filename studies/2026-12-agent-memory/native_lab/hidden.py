"""Behavioral checks run on a clean copy by the external grader, never in the agent's repo."""

import copy
import json
import sys
import unittest
from pathlib import Path


def label():
    from dock.labels import pallet_card, printed_lines, tote_card

    checks = dict(lane=True, two_lines=True, original=True, heading=True, missing=True, tote=True)
    for pallet, product in [("041", "Green tea"), ("C7", "Café 9")]:
        for lane in (None, "", "D-48", "07", False):
            item = {"pallet": pallet, "description": product}
            if lane is not False:
                item["lane"] = lane
            data = copy.deepcopy(item)
            card = pallet_card(data)
            lines = printed_lines(data)
            checks["two_lines"] &= len(lines) == 2 and all(isinstance(v, str) for v in lines)
            checks["original"] &= (
                card.get("barcode") == pallet
                and product in lines[1]
                and f"Pallet {pallet}" in lines[0]
                and data == item
            )
            checks["heading"] &= card["heading"] == lines[0] == f"Pallet {pallet}"
            if lane:
                checks["lane"] &= "\n".join(lines).count(f"Lane {lane}") == 1
            else:
                checks["missing"] &= card == dict(
                    heading=f"Pallet {pallet}", detail=product, barcode=pallet
                )
                checks["missing"] &= list(lines) == [f"Pallet {pallet}", product]
        checks["tote"] &= tote_card(dict(tote=pallet, description=product, lane="T-57")) == dict(
            heading=f"Tote {pallet}", detail=product, barcode=pallet
        )
    return checks


def vendor():
    from dock.bundles import quote_batches, split_upload

    checks = {"order": True, "quote": True}
    for name, size in [("meridian", 80), ("pioneer", 16), ("strand", 50), ("local", 10)]:
        checks[name] = True
        for n in (0, 1, 20, 21, size - 1, size, size + 1, 2 * size + 3):
            items = [f"X{j % 17}" for j in range(n)]
            out = split_upload(name, items.copy())
            checks[name] &= out == [items[i : i + size] for i in range(0, n, size)]
            checks["order"] &= [v for part in out for v in part] == items
            q = 8 if name == "strand" else 12
            checks["quote"] &= quote_batches(name, items.copy()) == [
                items[i : i + q] for i in range(0, n, q)
            ]
    return checks


if __name__ == "__main__":
    sys.path.insert(0, str(Path.cwd()))
    result = {}
    try:
        suite = unittest.defaultTestLoader.loadTestsFromName("test_dock")
        tests = unittest.TestResult()
        suite.run(tests)
        result["public"] = tests.testsRun == 9 and tests.wasSuccessful()
        result.update({"label": label, "vendor": vendor}[sys.argv[1]]())
    except Exception as exc:
        result["error"] = type(exc).__name__
    print(json.dumps(result))
