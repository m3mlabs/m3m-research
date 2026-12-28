"""Post hoc diagnostics, executed only in the same sandbox used by the primary checks."""

import json
import sys
import unittest
from pathlib import Path

if __name__ == "__main__":
    sys.path.insert(0, str(Path.cwd()))
    suite = unittest.defaultTestLoader.loadTestsFromName("test_dock")
    results = unittest.TestResult()
    suite.run(results)
    padded = None
    if sys.argv[1] == "label":
        from dock.labels import printed_lines

        lane = " 07 "
        lines = printed_lines(dict(pallet="041", description="Tea", lane=lane))
        padded = f"Lane {lane}" in "\n".join(lines)
    print(
        json.dumps(
            dict(
                count=results.testsRun,
                passed=results.testsRun > 0 and results.wasSuccessful(),
                assertion=bool(results.failures) and not results.errors,
                padded=padded,
            )
        )
    )
