"""Preserve every first-window observation separately from any later completions."""

import argparse
import hashlib
import json
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "paper"
LOCK = P / "first-window.json"
PATHS = {
    "queue_writer": ("allocation/authors", 5120),
    "queue_reader": ("allocation/ratification/qwen", 4480),
    "late_writer": ("at-review/authors", 3030),
    "late_reader": ("at-review/readers", 1236),
    "quiet": ("quiet/ratification/qwen", 5184),
}


def utc(h, m):
    return datetime(2026, 12, 25, h, m, tzinfo=timezone.utc)


ORIGINAL = dict(
    queue_writer=utc(4, 30),
    queue_reader=utc(4, 30),
    late_writer=utc(5, 10),
    late_reader=utc(5, 10),
    quiet=utc(5, 20),
)
OPEN = utc(5, 20)
END = utc(14, 30)


def digest(arr):
    h = hashlib.sha256()
    for code in arr:
        assert len(code) == 64 and len(bytes.fromhex(code)) == 32
        h.update(bytes.fromhex(code))
    return h.hexdigest()


def files(root, name):
    paths = sorted((root / PATHS[name][0]).glob("*.json"))
    assert len(paths) <= PATHS[name][1]
    assert all(p.is_file() and not p.is_symlink() for p in paths)
    return paths


def hashes(paths):
    return [hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]


def read_lock(path):
    z = json.loads(path.read_text(encoding="utf8"))
    assert set(z) == {"at", "streams"} and set(z["streams"]) == set(PATHS)
    assert OPEN <= datetime.fromisoformat(z["at"]) and z["at"].endswith("+00:00")
    for name, t in z["streams"].items():
        assert set(t) == {"n", "digest"} and 0 <= t["n"] <= PATHS[name][1]
        digest([t["digest"]])
        if not t["n"]:
            assert t["digest"] == digest([])
    assert z["streams"]["queue_writer"]["n"] >= 3530
    return z


@lru_cache(maxsize=1)
def lock():
    return read_lock(LOCK) if LOCK.exists() else None


def original_count(name, observed):
    cutoff = lock()
    n = observed if cutoff is None else cutoff["streams"][name]["n"]
    assert 0 <= n <= observed <= PATHS[name][1]
    return n


def matched(name, n, start, first, seal):
    """n counts receipt files, starting at one. A writer repeat shares its file."""
    assert n > 0
    if seal is not None and n > seal["streams"][name]["n"]:
        assert start >= datetime.fromisoformat(seal["at"])
        if first:
            assert start < END
        return False
    if first:
        assert start < ORIGINAL[name]
    return True


def verify(ordered, seal):
    """Verify each stream, ordering between streams and the original receipt inventory."""
    early = {}
    additional = {}
    for name, (_, size) in PATHS.items():
        early[name], additional[name] = [], []
        stamps = []
        for i, r in enumerate(ordered.get(name, ())):
            repeat = name == "queue_writer" and r["copy"] == "again"
            if repeat:
                assert (
                    stamps and stamps[-1] == r["sha256"] and ordered[name][i - 1]["copy"] == "first"
                )
            else:
                stamps.append(r["sha256"])
            n = len(stamps)
            first = {
                "queue_writer": (n - 1) % 8 == 0 and not repeat,
                "queue_reader": (n - 1) % 7 == 0,
                "late_writer": str(r["copy"]) == "1",
                "late_reader": False,
                "quiet": not i or r["id"] != ordered[name][i - 1]["id"],
            }[name]
            original = matched(name, n, datetime.fromisoformat(r["requested_utc"]), first, seal)
            if original and seal:
                assert r["receipt_utc"] <= seal["at"]
            (early if original else additional)[name].append(r)
        assert len(stamps) == len(set(stamps)) <= size
        if seal:
            t = seal["streams"][name]
            assert t["n"] <= len(stamps) and digest(stamps[: t["n"]]) == t["digest"]

    def before(a, b):
        if a and b:
            assert max(x["receipt_utc"] for x in a) <= min(x["requested_utc"] for x in b)

    old_search = early["late_writer"] + early["late_reader"]
    before(early["queue_writer"] + early["queue_reader"], old_search)
    if len(early["queue_reader"]) < 4480:
        assert all(datetime.fromisoformat(x["requested_utc"]) >= utc(4, 30) for x in old_search)
    if additional["late_writer"] or additional["late_reader"]:
        assert len(ordered["queue_reader"]) == 4480
    before(ordered.get("queue_reader", []), additional["late_writer"] + additional["late_reader"])
    if early["quiet"] or additional["quiet"]:
        assert len(ordered["late_writer"]) == 3030 and len(ordered["late_reader"]) == 1236
        before(ordered["late_writer"] + ordered["late_reader"], ordered["quiet"])
    if additional["quiet"]:
        assert len(ordered["queue_reader"]) == 4480
        before(ordered["queue_reader"], additional["quiet"])
    return {name: (len(early[name]), len(additional[name])) for name in PATHS}


def seal_first(root):
    if not __debug__ or datetime.now(timezone.utc) < OPEN or LOCK.exists():
        raise RuntimeError("Requires the end of the original windows and a new seal")
    streams = {}
    for name in PATHS:
        paths = files(root, name)
        streams[name] = dict(n=len(paths), digest=digest(hashes(paths)))
    assert streams["queue_writer"]["n"] >= 3530
    stamp = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    with LOCK.open("x", encoding="utf8") as f:
        json.dump(dict(at=stamp, streams=streams), f, sort_keys=True, indent=2)
        f.write("\n")
    assert read_lock(LOCK)["streams"] == streams
    print(stamp, {k: x["n"] for k, x in streams.items()})


def continuation(root, name):
    """Only callable by the separate local runner, after the seal and before the new cutoff."""
    seal = read_lock(LOCK)
    now = datetime.now(timezone.utc)
    if not __debug__ or not datetime.fromisoformat(seal["at"]) <= now < END:
        raise RuntimeError("Outside the second collection window")
    for phase, (_, size) in PATHS.items():
        paths = files(root, phase)
        t = seal["streams"][phase]
        assert len(paths) >= t["n"] and digest(hashes(paths[: t["n"]])) == t["digest"]
        if phase == name:
            if len(paths) == size:
                raise RuntimeError("Stream is already complete")
            return END
        assert len(paths) == size, phase
    raise KeyError(name)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--seal", type=Path, required=True)
    seal_first(p.parse_args().seal.resolve())
