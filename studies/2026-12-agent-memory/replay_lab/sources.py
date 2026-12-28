"""Pin public data and keep the original artifacts outside the participant's environment."""

import argparse
import hashlib
import json
import re
import subprocess
import tempfile
from pathlib import Path

from field_lab.history import ENV, git, show

HERE = Path(__file__).parent
RAW = HERE.parent / ".cache" / "replay-v1"
LOCK = json.loads((HERE / "sources.json").read_text())
SHA = re.compile("[0-9a-f]{40}")
FULL_NAME = re.compile(r"[\w.-]+/[\w.-]+")
DOWNLOAD = {**ENV, "GIT_ALLOW_PROTOCOL": "https", "GIT_TERMINAL_PROMPT": "0", "GIT_LFS_SKIP_SMUDGE": "1"}


def checksum(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inputs(raw):
    for source, entry in LOCK.items():
        for name, expected in entry["files"].items():
            path = raw / (source + "-" + Path(name).name)
            yield source, path, expected, name


def datasets(raw, fetch=False):
    for source, path, expected, name in inputs(raw):
        if path.is_file() and checksum(path) == expected:
            continue
        if not fetch or path.exists():
            raise ValueError(
                f"Missing or damaged source {path}. Move damaged files aside before fetching."
            )
        lock = LOCK[source]
        url = f"https://huggingface.co/datasets/{lock['dataset']}/resolve/{lock['revision']}/{name}"
        with tempfile.TemporaryDirectory(dir=raw) as folder:
            temp = Path(folder) / path.name
            subprocess.run(
                [
                    "curl",
                    "-q",
                    "--proto",
                    "=https",
                    "--http1.1",
                    "-fsSL",
                    "--retry",
                    "3",
                    "--retry-all-errors",
                    "--max-time",
                    "600",
                    "--max-filesize",
                    "550000000",
                    "-o",
                    temp,
                    url,
                ],
                check=True,
                env=DOWNLOAD,
            )
            if checksum(temp) != expected:
                raise ValueError(f"Checksum mismatch for {name}")
            temp.rename(path)
    spec = LOCK["vibe"]
    mirror(
        raw / "vibe.git",
        "huggingface.co/datasets/" + spec["dataset"],
        spec["revision"],
        fetch,
        shallow=True,
    )


def mirror(dest, host_path, rev, fetch=False, shallow=False):
    if not SHA.fullmatch(rev):
        raise ValueError("Invalid revision")
    if fetch and not dest.exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
            clone = Path(folder) / "bare"
            subprocess.run(
                ["git", "init", "--quiet", "--bare", "--template=", clone], check=True, env=DOWNLOAD
            )
            subprocess.run(
                [
                    "git",
                    "-C",
                    clone,
                    "-c",
                    "credential.helper=",
                    "-c",
                    "core.hooksPath=/dev/null",
                    "fetch",
                    "--no-tags",
                    "--no-recurse-submodules",
                    *(["--depth=1"] if shallow else []),
                    "https://" + host_path,
                    rev,
                ],
                check=True,
                env=DOWNLOAD,
                timeout=1800,
            )
            git(clone, "update-ref", "refs/heads/frozen", rev)
            git(clone, "symbolic-ref", "HEAD", "refs/heads/frozen")
            clone.rename(dest)
    if not dest.is_dir() or show(dest, "rev-parse", "--verify", rev + "^{commit}") != rev:
        raise ValueError(f"Missing pinned mirror {dest}")
    if not shallow and show(dest, "rev-parse", "--is-shallow-repository") != "false":
        raise ValueError(f"Incomplete history in {dest}")
    return dest


def traces(raw):
    """Index names and object IDs only. No provider messages or agent text enter the catalog."""
    seen = {}
    tip = LOCK["vibe"]["revision"]
    listing = git(raw / "vibe.git", "ls-tree", "-rz", tip, "history")
    for line in listing.rstrip(b"\0").split(b"\0"):
        meta, path = line.decode().split("\t")
        mode, kind, oid = meta.split()
        _, language, slug, name, filename = path.split("/")
        key = name.lower()
        if (
            mode != "100644"
            or kind != "blob"
            or key in seen
            or not SHA.fullmatch(oid)
            or not re.fullmatch(re.escape(slug.lower()) + r"-[0-9]+", key)
            or filename != name + ".traj.json"
        ):
            raise ValueError(f"Unexpected history entry {path}")
        seen[key] = dict(language=language, blob=oid, path=path)
    if len(seen) != 3634:
        raise ValueError("Incomplete history release")
    return seen


def repositories(raw, fetch=False):
    pins = json.loads((HERE / "mirrors.json").read_text())
    for name, pin in pins.items():
        if not FULL_NAME.fullmatch(name):
            raise ValueError(name)
        repo = raw / "mirrors" / (name.replace("/", "__") + ".git")
        if "reuse" in pin:
            existing = raw.parent / "public" / (pin["reuse"] + ".git")
            if existing.is_dir():
                repo = existing
        yield name.lower(), mirror(repo, "github.com/" + name + ".git", pin["tip"], fetch), pin["tip"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--fetch", action="store_true", help="Download missing pinned public inputs")
    parser.add_argument("--with-repos", action="store_true")
    args = parser.parse_args()
    if args.fetch:
        args.raw.mkdir(mode=0o700, exist_ok=True, parents=True)
    datasets(args.raw, args.fetch)
    print(f"{len(LOCK)} public sources verified. {len(traces(args.raw))} trajectory IDs indexed.")
    if args.with_repos:
        print(len(list(repositories(args.raw, args.fetch))), "repository tips verified.")
