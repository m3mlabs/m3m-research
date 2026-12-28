"""Execution plan for the historical Black checks."""

MAIN = "black.py"
PKG = "src/black/__init__.py"
PHASES = {
    "before": ("1382eabb3f27d7c9cd5328fb7fddd1ded98121fb", MAIN),
    "merged": ("8d6d92aa5b5248b5ff70ebf7977f8af5cbcb10b9", MAIN),
    "release": ("235412635e91950c8ef2d9ebe777f97fffd4f01d", PKG),
    "pre_fix": ("bc138d12630ec38cb1b11b2fb2ca8762ac2ae7a4", PKG),
    "repair": ("4d71d74a442ccc6c309a0667147997c1eeb755fd", PKG),
}


def trials():
    for phase in PHASES:
        change = {"before": "skip", "repair": "restore"}.get(phase, "omit")
        for action in ("observed", change):
            for installed in (False, True):
                for repeat in (1, 2):
                    yield dict(stage=phase, action=action, installed=installed, repeat=repeat)
