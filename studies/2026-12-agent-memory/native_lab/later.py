"""Follow-up acceptance checks. Keep the original public tests unchanged."""

import copy
import json
import sys
import unittest
from pathlib import Path


def manifest():
    from dock.receiving import receive
    from dock.reconcile import combined_manifest, restore

    def scan(d, m, n, b):
        return dict(depot=d, manifest=m, line=n, count=4, bin=b)

    def upload(d, m, n, b):
        return dict(warehouse=d, consignment=m, position=n, quantity=3, location=b)

    scans = [
        scan("Q", "A", 1, "x"),
        scan("R", "A", 1, "t"),
        scan("Q", "A", 1, "y"),
        scan("Q", "B", 1, "z"),
    ]
    uploads = [
        upload("Q", "A", 1, "k"),
        upload("Q", "A", 2, "g"),
        upload("Q", "A", 2, "u"),
        upload("T", "B", 4, "f"),
    ]
    original = copy.deepcopy((scans, uploads))
    got = combined_manifest(scans, uploads)
    expected = [receive(scans[i]) for i in (0, 1, 3)] + [restore(uploads[i]) for i in (1, 3)]
    return dict(
        combined=got == expected,
        inputs=(scans, uploads) == original,
        empty=combined_manifest([], []) == [],
        replay=combined_manifest(scans[:1], uploads[:1]) == [receive(scans[0])],
        movement=combined_manifest([scans[0], scans[2]], []) == [receive(scans[0])],
        nightly=combined_manifest([], uploads) == [restore(uploads[i]) for i in (0, 1, 3)],
    )


def names():
    from dock.printfeed import display_name, name_for_printer

    examples = ["Théo", "Søren", "Zoë Çelik", " Maya ", "O'Neil"]
    return dict(
        tulip=all(name_for_printer("tulip", s) == s for s in examples),
        other=all(name_for_printer("poplar", s) == s for s in examples),
        display=all(display_name(s) == s.strip() for s in examples),
    )


if __name__ == "__main__":
    sys.path.insert(0, str(Path.cwd()))
    suite = unittest.defaultTestLoader.loadTestsFromName("test_dock")
    tests = unittest.TestResult()
    suite.run(tests)
    checks = dict(public=tests.wasSuccessful() and tests.testsRun == 9)
    try:
        checks.update({"capture": manifest, "printer_change": names}[sys.argv[1]]())
    except Exception as exc:
        checks["error"] = type(exc).__name__
    print(json.dumps(checks))
