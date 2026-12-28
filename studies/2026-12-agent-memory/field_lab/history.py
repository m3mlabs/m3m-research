"""Create complete ancestry-only packs so the answer cannot leak through Git objects."""

import argparse
import hashlib
import json
import os
import re
import subprocess
import tempfile
from pathlib import Path

from .cases import HISTORIES

ENV = dict(
    PATH="/usr/bin:/bin:/opt/homebrew/bin",
    GIT_CONFIG_NOSYSTEM="1",
    GIT_CONFIG_GLOBAL="/dev/null",
    GIT_ALLOW_PROTOCOL="file",
    GIT_NO_REPLACE_OBJECTS="1",
)


def git(folder, *args, data=None):
    p = subprocess.run(
        ["git", "-C", folder, *args], env=ENV, input=data, capture_output=True, timeout=360
    )
    if p.returncode:
        raise ValueError((args[:2], p.stderr.decode(errors="replace")[:500]))
    return p.stdout


def show(folder, *args):
    return git(folder, *args).decode().strip()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pack(repo, cache, rev):
    if not re.fullmatch("[0-9a-f]{40}", rev):
        raise ValueError(rev)
    path = cache / rev
    if path.is_dir():
        return path
    with tempfile.TemporaryDirectory(dir=cache) as tmp:
        files = Path(tmp) / "files"
        files.mkdir()
        # Do not borrow from the source repo. No other revisions, refs or remotes are attached.
        git(repo, "pack-objects", "--revs", "--quiet", str(files / "pack"), data=f"{rev}\n".encode())
        os.rename(files, path)
    return path


def details(source, key, patch):
    h = HISTORIES[key]
    repo = source / (h.project + ".git")
    commit = getattr(h, patch)
    parent = show(repo, "rev-parse", commit + "^")
    if patch != "earlier":
        git(repo, "merge-base", "--is-ancestor", h.earlier, parent)
        git(repo, "merge-base", "--is-ancestor", h.proposal, h.correction)
    if h.plugin:
        other = source / "pytest-xdist.git"
        plugin = h.plugin[("earlier", "proposal", "comparison").index(patch)]
        if int(show(other, "show", "-s", "--format=%ct", plugin)) > int(
            show(repo, "show", "-s", "--format=%ct", commit)
        ):
            raise ValueError("Companion from the future")
    else:
        plugin = None
    diff = git(repo, "diff", "--no-renames", "--binary", parent, commit)
    return dict(
        project=h.project,
        earlier=h.earlier,
        parent=parent,
        commit=commit,
        plugin=plugin,
        date=show(repo, "show", "-s", "--format=%cs", commit),
        start=show(repo, "show", "-s", "--format=%cs", h.earlier),
        files=len(git(repo, "ls-tree", "-rz", "--name-only", parent).split(b"\0")) - 1,
        commits=int(show(repo, "rev-list", "--count", f"{h.earlier}..{parent}")),
        diff_hash=digest(diff),
        tree=show(repo, "rev-parse", commit + "^{tree}"),
        **{"source": repo, "diff": diff},
    )


def prepare(source, cache):
    cache.mkdir(exist_ok=True, parents=True)
    dest = []
    for key, h in HISTORIES.items():
        for patch in ("earlier", "proposal", "comparison"):
            info = details(source, key, patch)
            repo = info.pop("source")
            info.pop("diff")
            print("packing", key, patch, info["parent"][:10], flush=True)
            pack(repo, cache, info["parent"])
            if h.plugin:
                # Only the matching companion source snapshot enters the project.
                other = source / "pytest-xdist.git"
                git(other, "merge-base", "--is-ancestor", h.plugin[0], info["plugin"])
                tree = show(other, "rev-parse", info["plugin"] + "^{tree}")
                pack(other, cache, tree)
            dest.append(dict(key=key, task=patch, **info))
    return dest


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--cache", type=Path, required=True)
    args = parser.parse_args()
    data = prepare(args.source.resolve(), args.cache.resolve())
    (args.cache / "index.json").write_text(json.dumps(data, indent=2) + "\n")
