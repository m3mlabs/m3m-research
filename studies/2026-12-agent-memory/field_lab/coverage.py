"""A content diagnostic selected after both Sol runs concentrated on class setup."""

from .cases import HISTORIES

EARLIER_REVIEW = "2ae8242d"
SENTENCES = (
    'The `unittest.SkipTest` comment in `unittest.py` (around line 360) still says it is "only needed for nose".',
    "The `isnosetest` helper and the `SkipTest` conversion are still live code paths, so the patch is right to leave them.",
    "Check that `testing/python/integration.py` or the unittest tests cover the `SkipTest` conversion and the `__test__` handling without nose.",
)
BOTH = (
    "TestCase methods use unittest's result handler. Pytest runs setUpClass in an autouse fixture. "
    "Plain test functions also bypass the handler. A unittest.SkipTest escaping either path needs "
    "conversion for pytest to count a skip. When changing the adapters, check skips from class "
    "setup and plain test calls."
)
NEW = {"quote": " ".join(SENTENCES), "both": BOTH}
LABELS = ("pointer", "quote", "background", "both", "reason")


def note(key, arm):
    if key == "skip" and arm in NEW:
        return NEW[arm]
    if arm in ("reason", "pointer"):
        return getattr(HISTORIES[key], arm)
    if arm in ("background", "natural"):
        return None
    raise ValueError(arm)


def rotation(repeat):
    offset = (0, 2, 4)[repeat]
    block = LABELS[offset:] + LABELS[:offset]
    return [("skip", arm) for arm in block]
