"""Copied beside the probes into a network-disabled checkout during evaluation."""

import json
import sys
import traceback


def run(case):
    import black_probes
    import click_probes

    results = []
    for check, name, group in (black_probes.CHECKS | click_probes.CHECKS)[case]:
        try:
            check()
        except Exception as exc:
            short = traceback.extract_tb(exc.__traceback__)[1]
            problem = f"{type(exc).__name__} at {short.name}, line {short.lineno}"
        else:
            problem = None
        results.append(dict(name=name, group=group, ok=problem is None, summary=problem or "Passed"))
    return results


if __name__ == "__main__":
    print(json.dumps(run(int(sys.argv[1]))))
