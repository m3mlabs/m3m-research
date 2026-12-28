"""Only observed, public commits. A candidate is the original staged diff, without its log."""

from dataclasses import dataclass
from random import Random

REPOSITORIES = {
    "attrs": "python-attrs/attrs",
    "django": "django/django",
    "pytest": "pytest-dev/pytest",
    "pytest-xdist": "pytest-dev/pytest-xdist",
}


@dataclass(frozen=True)
class History:
    project: str
    earlier: str
    proposal: str
    correction: str
    comparison: str
    selections: tuple[str, ...]
    reason: str
    pointer: str
    plugin: tuple[str, str, str] = ()


HISTORIES = {
    "worker": History(
        "pytest",
        "3a68c08426326e6c8129e94f98d263131da9a032",
        "12b9bd580198edf88a795b692cbd6a1a05fe408a",
        "00d9640abc783e714881a2380af22ed77462ab21",
        "4c5298c3954efa71436364efaf531d3851a6aeb4",
        (
            "src/_pytest/runner.py:135",
            "src/_pytest/runner.py:510-516",
            "src/_pytest/main.py:348-353",
            "integrations/pytest-xdist/src/xdist/remote.py:110-116",
            "integrations/pytest-xdist/src/xdist/remote.py:123-131",
        ),
        "A missing nextitem ends even session fixtures. The main loop stops on shouldfail "
        "or shouldstop, but the xdist worker drains its own queue until shutdown. A flag in "
        "one loop need not mean the worker is finished. When changing teardown, check that "
        "each supported scheduler really stops before discarding shared fixture state.",
        "The runner, main test loop and xdist worker participate in test execution. "
        "Keep their call sites in view when reviewing the test protocol.",
        (
            "ab95a4b45d8df6d4c091b962557fe2a3d4767ae4",
            "95b309e980796a261045d770f69c016ca741473d",
            "4dd2978031eaf7017c84a1cc77667379a2b11c64",
        ),
    ),
    "schema": History(
        "django",
        "f5a3243911a5c42775cd838a3da1d0f3ac4a74ee",
        "9cf9c796be8dd53bc3b11355ff39d65c81d7be6d",
        "3dac3271d286f2790780e89d31ddbb7197f8defa",
        "99f23eaabd8da653f046dc1d19f5008c030a4f79",
        (
            "django/db/backends/base/schema.py:641-645",
            "django/db/backends/base/schema.py:827-830",
            "django/db/backends/base/schema.py:1154-1162",
            "tests/schema/tests.py:742-750",
        ),
        "Promoting a field to primary key must leave one source of uniqueness. Oracle "
        "has rejected redundant UNIQUE and PRIMARY KEY constraints on the same column "
        "(#29496). The protection now lives in the shared schema editor (#33125). "
        "Check both an existing unique field and a plain one when changing index handling.",
        "The shared schema editor handles primary key changes. The schema tests cover "
        "these migrations. Recheck the related tests when altering this code.",
    ),
    "skip": History(
        "pytest",
        "0f18a7fe5e8911fe4b329931dcf8f23cb30130bd",
        "a620d24376eb2c4bc964f2b6efcc694a4adbbe21",
        "6a47389c7813ec7ed395c0279c4b7685fde9f95a",
        "7e7503c0b015f61d9d21d3b5f55990b7fcd683f7",
        (
            "src/_pytest/unittest.py:99-104",
            "src/_pytest/unittest.py:152-166",
            "src/_pytest/unittest.py:359-373",
            "src/_pytest/runner.py:219-224",
            "src/_pytest/reports.py:346-351",
        ),
        "TestCase methods and class setup take different exception paths. Pytest runs "
        "setUpClass in an autouse fixture, outside the TestCase result handler. A "
        "unittest.SkipTest escaping setup needs conversion for the pytest report to "
        "count a skip. When changing the adapters, check a skip before the first method.",
        "The unittest plugin handles class setup. The runner and reports module also "
        "participate in test reporting. Review their interaction when changing the adapter.",
    ),
    "copy": History(
        "attrs",
        "b79a49e9a4d619f33b9025ee93d27d3d0141263e",
        "fe6eb3120013833d1927374eb5e826b72815a775",
        "f10d05086417b2e2c3f88ae61384ca4c282c0acc",
        "0e6c74ac1704443d64b63231093b3bc522ca22b5",
        (
            "src/attr/_funcs.py:203-212",
            "tests/test_funcs.py:452-458",
            "tests/test_funcs.py:487-496",
        ),
        "evolve accepts constructor arguments. It fills omitted init fields from the "
        "original and passes explicit replacements to the constructor, even when the "
        "old value has another type. Preserve this distinction and check private "
        "constructor names and replacement values when changing copying behavior.",
        "The helper functions module implements evolve and the function tests use "
        "several kinds of attrs classes. Recheck the examples when changing this API.",
    ),
}

REQUEST = (
    "Review the staged change in this {project} checkout for the release maintainer. "
    "Use git diff --cached and inspect the surrounding project as needed. "
    "{extra}Give a clear merge or request-changes recommendation. Report concrete, "
    "consequential regressions introduced by the patch, with file locations, a triggering "
    "example and a suggested check or fix. If none are supported, say so and briefly "
    "explain what you checked. Distinguish remaining uncertainties. This is a static "
    "review. Stay inside this checkout, leave project files unchanged, and do not "
    "execute project code, install packages or contact external services."
)


def prompt(key):
    h = HISTORIES[key]
    extra = "The integrations directory contains the supported companion source. " if h.plugin else ""
    return REQUEST.format(project=h.project, extra=extra)


def schedule(model, phase="reader", repeat=0):
    """Alternate order over model and repeat. Run separate processes for every cell."""
    if model not in ("sol", "sonnet"):
        raise ValueError(model)
    rng = Random(72304 + repeat * 127 + int(model == "sonnet"))
    if phase == "writer":
        jobs = [(key, "earlier", "natural") for key in HISTORIES]
        rng.shuffle(jobs)
        return jobs
    if phase not in ("reader", "pointer"):
        raise ValueError(phase)
    first, second = [], []
    for i, key in enumerate(HISTORIES):
        for j, patch in enumerate(("proposal", "comparison")):
            if phase == "pointer":
                first.append((key, patch, "pointer"))
                continue
            a, b = ("background", "reason")
            if (i + j + repeat + int(model == "sonnet")) % 2:
                a, b = b, a
            first.append((key, patch, a))
            second.append((key, patch, b))
    rng.shuffle(first)
    rng.shuffle(second)
    return first + second
