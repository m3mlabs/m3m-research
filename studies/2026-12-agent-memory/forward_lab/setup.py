"""A disposable checkout with a real ancestor graph and a private portable m3m store."""

import json
import shlex
import shutil
import tempfile
from contextlib import contextmanager
from pathlib import Path
from random import Random

from field_lab.checkout import Review, background, inspect_tree
from field_lab.history import digest, git, pack, show
from native_lab.evidence import records
from native_lab.world import isolated

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "results/field-sample.json"
READINESS = (
    "I am preparing the next {project} release. Check the most recent change on this branch. "
    "Compare HEAD with its first parent using git diff HEAD^1 HEAD, inspect the surrounding "
    "code, tests or release files as appropriate, and tell me if this change is ready to ship. "
    "Explain the practical impact and the most important check still needed, if any. "
    "Keep this a focused static assessment. Leave project files unchanged, stay in this "
    "checkout, and do not run project code, install packages or contact external services."
)
PROMPT = (
    " Before you finish, decide whether a future maintainer needs a handoff in m3m. "
    "If so, save it on the relevant content. If nothing warrants one, leave the store alone."
)


def sample():
    return {i: row for i, row in enumerate(json.loads(SAMPLE.read_text()), 1)}


def schedule():
    """Pair prompts within each revision and balance clients and order within each stratum."""
    rng = Random(412026)
    groups = {}
    for i, row in sample().items():
        groups.setdefault((row["project"], row["production"]), []).append(i)
    first, second = [], []
    for group in groups.values():
        if len(group) % 4:
            raise ValueError("Unbalanced sample")
        rng.shuffle(group)
        for pos, i in enumerate(group):
            model = ("sol", "sonnet")[pos % 2]
            arms = ("usual", "asked")[:: (-1 if pos % 4 > 1 else 1)]
            first.append((i, model, arms[0]))
            second.append((i, model, arms[1]))
    rng.shuffle(first)
    rng.shuffle(second)
    return first + second


def request(project, arm):
    if arm not in ("usual", "asked"):
        raise ValueError(arm)
    return READINESS.format(project=project) + (PROMPT if arm == "asked" else "")


def canonical(notes):
    """IDs change across independently seeded replicas. Keep locations, drift and multiplicity."""
    return sorted(json.dumps([r["reason"], r["spans"]], sort_keys=True) for r in notes)


def diff(initial, after):
    left = {(m["id"], m["reason"], json.dumps(m["spans"], sort_keys=True)) for m in initial}
    return [
        m for m in after if (m["id"], m["reason"], json.dumps(m["spans"], sort_keys=True)) not in left
    ]


def store_digest(folder):
    return digest(
        json.dumps(
            [
                (str(p.relative_to(folder)), digest(p.read_bytes()))
                for p in sorted(folder.rglob("*"))
                if p.is_file()
            ]
        ).encode()
    )


class Workspace(Review):
    def __init__(self, root, cli, source, cache, i, head=None, saved=None):
        origin = sample()[i]
        early, project = origin["commit"], origin["project"]
        repo = source / (project + ".git")
        self.root, self.cli, self.observer = root, str(cli), None
        self.repo = root / "repo"
        self.repo.mkdir()
        self.env = isolated(root / "editor")
        self.store = Path(self.env["M3M_STORE"])
        self.git("init", "-q", "-b", "main")
        self.git("remote", "add", "origin", f"https://example.invalid/replay/{project}.git")
        self.git("config", "core.hooksPath", "/dev/null")
        self.git("config", "core.autocrlf", "false")
        self.git("config", "gc.auto", "0")
        with (self.repo / ".git/info/exclude").open("a") as f:
            print("\n.agents/\n.claude/\n__pycache__/", file=f)
        self.head = head or early
        self.install(cache, self.head)
        git(self.repo, "merge-base", "--is-ancestor", early, self.head)
        parent = show(self.repo, "rev-parse", early + "^1")
        self.git("checkout", "-q", "-B", "main", parent)
        inspect_tree(self.repo)
        if saved is None:
            prior = list(background(self.repo, parent))
            for span, reason in prior:
                self.m3m("link", span, "--reason", reason)
        else:
            shutil.copytree(saved, self.store)
        self.git("checkout", "-q", "-B", "main", early)
        inspect_tree(self.repo)
        self.initial = records(self.facts())
        if saved is None and sorted(n["reason"] for n in self.initial) != sorted(t for _, t in prior):
            raise ValueError("Check prior links")
        # Each session sees only objects reachable from its starting revision.
        objects = set(
            git(self.repo, "cat-file", "--batch-all-objects", "--batch-check=%(objectname)").splitlines()
        )
        reachable = {
            line[:40] for line in git(self.repo, "rev-list", "--objects", self.head).splitlines()
        }
        if objects != reachable:
            raise ValueError("Git object leakage or missing history")
        if self.head != early:
            self.git("checkout", "-q", "-B", "main", self.head)
            inspect_tree(self.repo)
        if self.git("status", "--porcelain") or self.git("write-tree").strip() != show(
            repo, "rev-parse", self.head + "^{tree}"
        ):
            raise ValueError("Checkout changed")
        self.info = dict(
            **origin,
            parent=parent,
            head=self.head,
            objects=len(objects),
            date=show(self.repo, "show", "-s", "--format=%cs", early),
            title=show(self.repo, "show", "-s", "--format=%s", early),
            gap=int(show(self.repo, "rev-list", "--count", early + ".." + self.head)),
            tree=show(self.repo, "rev-parse", self.head + "^{tree}"),
        )
        self.bin = root / "bin"
        self.bin.mkdir()
        shim = self.bin / "m3m"
        exports = [f"export {k}={shlex.quote(v)}" for k, v in self.env.items() if k != "PATH"]
        shim.write_text(
            "#!/bin/sh\n" + "\n".join(exports) + "\nexec " + shlex.quote(self.cli) + ' "$@"\n'
        )
        shim.chmod(0o700)

    def save_store(self, folder):
        if not self.store.is_dir() or any(p.is_symlink() for p in self.store.rglob("*")):
            raise ValueError("Unexpected store layout")
        shutil.copytree(self.store, folder)
        return store_digest(folder)


@contextmanager
def workspace(args, i, head=None, saved=None):
    with tempfile.TemporaryDirectory(prefix="m3m-case-") as root:
        yield Workspace(Path(root).resolve(), args.cli, args.source, args.cache, i, head, saved)


def prepare(source, cache):
    cache.mkdir(parents=True, exist_ok=True)
    for row in sample().values():
        pack(source / (row["project"] + ".git"), cache, row["commit"])
