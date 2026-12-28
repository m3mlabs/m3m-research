"""Build a deterministic archive from an explicit set of derived study files."""

import argparse
import ast
import collections
import hashlib
import posixpath
import re
import zipfile
from pathlib import Path

BASE = Path(__file__).resolve().parents[1]
FOLDER = "coding-memory"
ALLOW = {
    "": ("pyproject.toml", "requirements-macos.txt", "checkpoint.json"),
    "paper_lab": ("*.py",),
    "manuscript": ("*.py",),
    "companion": (
        "*.py",
        "base.html",
        "read.css",
        "read.js",
        "overview.js",
        "effects.js",
        "calendar.js",
        "citations.js",
        "authors.js",
        "reviews.js",
        "reports.js",
        "status.js",
        "dates.js",
        "displays.js",
        "acceptance.js",
        "advisor.js",
        "queue.js",
        "release.js",
        "reward.js",
        "handoffs.js",
        "revisions.js",
        "repeats.js",
        "tickets.js",
        "transfer.js",
        "request.js",
        "retrieval.js",
        "nominations.js",
        "triage.js",
        "check.cjs",
    ),
    "review": ("*.py", "*.md", "*.csv", "*.json", "*.bib"),
    "paper": ("*.md", "*.tsv", "*.csv", "*.json", "*.jsonl"),
    "paper/notes": ("*.tsv",),
    "paper/opportunity": ("*.tsv",),
    "paper/labels": ("*.tsv",),
    "paper/exposure": ("*.tsv",),
    "paper/path-ratings": ("*.tsv",),
    "paper/inspection-ratings": ("*.tsv",),
    "paper/request-ratings": ("*.tsv",),
    "paper/control-ratings": ("*.tsv",),
    "paper/line-ratings": ("*.tsv",),
    "paper/alerts": ("*.tsv",),
    "paper/thread-audit": ("*.tsv",),
    "paper/forecasts": ("*.tsv",),
    "paper/authors": ("*.tsv",),
    "paper/authors/repeat": ("*.tsv",),
    "paper/syntax": ("*.tsv",),
    "paper/precision": ("*.tsv",),
    "paper/claims": ("*.tsv",),
    "paper/returns": ("*.tsv",),
    "paper/questions": ("*.tsv",),
    "paper/obligations": ("*.tsv",),
    "paper/answers": ("*.tsv",),
    "notes": ("replay-search.md", "runtime.md", "forward-wording.md"),
    "replay_lab": ("*.py", "*.txt", "parse.jl", "mirrors.json", "sources.json"),
    "forward_lab": ("python-3.12.14.txt", "later_checks.py", "mechanism.py"),
    "results": (
        "replay.csv",
        "replay.json",
        "replay-*.csv",
        "replay-*.json",
        "replay-stream.jsonl",
        "forward-paired.csv",
        "forward-writers.csv",
        "forward-crossed.csv",
        "forward-extended.csv",
        "forward-wording.csv",
        "forward-mechanism.json",
        "forward-shipped.json",
    ),
    "templates": ("replay.html", "replay-julia.html", "LICENSE", "context.txt", "skill.txt"),
}
PRIVATE = re.compile(
    r"(?i:github\.com/notifications/unsubscribe(?:-auth)?/[a-z0-9_=-]{10})|"
    r"/Users/[a-zA-Z0-9]|/(?:private/)?var/folders/[a-zA-Z0-9]|/private/tmp/(?!arb/r1/)[\w.-]+"
    r"|[a-zA-Z0-9._+-]+@(?!example\.invalid\b)[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}"
    r"|(?i:sk-ant-[a-zA-Z0-9_-]{18}|sk-proj-[a-zA-Z0-9_-]{18}|gh[pousr]_[a-z0-9]{25}|"
    r"bearer\s+[a-z0-9_-]{20}|toolu_[a-z0-9]{12}|-----BEGIN [A-Z ]*PRIVATE KEY-----)"
)
LOCAL = {
    "field_lab",
    "log_lab",
    "replay_lab",
    "forward_lab",
    "scale_lab",
    "native_lab",
    "memory_lab",
    "paper_lab",
    "manuscript",
    "review",
    "companion",
}


def imports(path):
    if path.suffix != ".py":
        return
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names = [n.name for n in node.names]
        elif isinstance(node, ast.ImportFrom):
            names = [node.module] if node.module else [n.name for n in node.names]
            if node.level:
                assert node.level == 1
                names = [path.parent.name + "." + n for n in names]
        else:
            continue
        for name in names:
            head = name.partition(".")[0]
            if head in LOCAL:
                package = BASE / head
                if (package / "__init__.py").exists():
                    yield package / "__init__.py"
                if name != head:
                    yield BASE / (name.replace(".", "/") + ".py")
            elif (BASE / (name + ".py")).is_file():
                yield BASE / (name + ".py")


def scan_text(rel, text):
    # This one exact filename is the public version-specific SwiftPM manifest
    # at apple/swift-argument-parser d67151be. Its spelling resembles an email.
    if rel in {"paper/issue-locations.jsonl", "paper/issue-routes.jsonl"}:
        manifest = '"path":"Package' + "@" + 'swift-5.8.swift"'
        text = text.replace(manifest, '"path":"SwiftPM"')
    # Only these literal file paths and two checked revision/path citations
    # contain a commercial at sign. Never change the bytes stored in the ZIP.
    if rel in {
        "paper/" + stem + ".jsonl"
        for stem in (
            "advance-history",
            "advance-review",
            "advance-screen",
            "advance-search",
            "citation-history",
            "citation-review",
            "citation-screen",
            "moves-frame",
            "moves-review",
            "moves-sample",
        )
    }:
        for v in ("5.5", "5.6", "5.8"):
            text = text.replace('"Package' + "@" + f'swift-{v}.swift"', '"SwiftPM"')
        for suffix in ("13-108", "142-152", "65-69", "66-69", "90-96", "93-96"):
            text = text.replace('"Package' + "@" + f'swift-5.8.swift:{suffix}"', '"SwiftPM"')
    if rel == "paper/moves-frame.jsonl":
        text = text.replace("/_static/docset-icon" + "@" + '2x.png"', '/_static/icon"')
        text = text.replace("/system/systemd-cryptsetup" + "@" + "root.service.d/", "/service/")
    if rel in {"paper/questions/directed-0033.tsv", "paper/directed-files.jsonl"}:
        for rev, loc in (("2af3a7a9d", "CHANGELOG.rst:12-15"), ("b4ae267", "index.js:181-186")):
            text = text.replace(rev + "@" + loc, rev + "/" + loc)
    return PRIVATE.search(text)


def gather():
    pending = [p for rel, pats in ALLOW.items() for pat in pats for p in (BASE / rel).glob(pat)]
    out = {}
    while pending:
        path = pending.pop()
        rel = path.relative_to(BASE).as_posix()
        if rel in out:
            continue
        if not path.is_file() or path.resolve() != path or ".." in path.parts:
            raise ValueError(rel)
        body = path.read_bytes()
        text = body.decode("utf-8")
        if match := scan_text(rel, text):
            raise ValueError(
                ("Check potential private material", rel, text[: match.start()].count("\n") + 1)
            )
        # Posting lists for all historical edits and the later forward inventory.
        limit = {"paper/citation-patches.jsonl": 48, "paper/advance-patch.jsonl": 78}.get(rel, 30)
        if b"\x00" in body or len(body) > limit * 1024**2:
            raise ValueError(rel)
        out[rel] = body
        pending.extend(imports(path))
    for asset in re.findall(
        r'here / "([^"]+\.(?:js|html|css))"', out["companion/evidence.py"].decode()
    ):
        if "companion/" + asset not in out:
            raise ValueError(("Missing explorer source", asset))
    # Publish the original proposal verbatim as text. Its links refer to the
    # earlier pilot repository. Keep the original search protocol byte-exact.
    for dest, origin in (
        ("README.md", "templates/start.md"),
        ("notes/scale.md", "templates/earlier.md"),
        ("notes/scale-proposal.txt", "notes/scale.md"),
    ):
        path = BASE / (dest if (BASE / "SHA256SUMS").exists() else origin)
        if path.resolve() != path or PRIVATE.search(path.read_text(encoding="utf-8")):
            raise ValueError(origin)
        out[dest] = path.read_bytes()
    for key, body in out.items():
        if key.endswith(".md"):
            for ref in re.findall(r"\[[^\[\]]*\]\(([^)]*)\)", body.decode()):
                if not ref or ref.startswith(("#", "http:", "https:", "mailto:")):
                    continue
                item = posixpath.normpath(str(Path(key).parent / ref.split("#")[0]))
                if item not in out:
                    raise ValueError(("Missing evidence link", key, ref))
    return out


def pack(files, dest):
    manifest = "".join(
        hashlib.sha256(b).hexdigest() + "  " + k + "\n" for k, b in sorted(files.items())
    )
    dest.parent.mkdir(exist_ok=True, parents=True)
    with zipfile.ZipFile(dest, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, value in sorted((files | {"SHA256SUMS": manifest.encode()}).items()):
            info = zipfile.ZipInfo(FOLDER + "/" + name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, value, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(dest) as z:
        assert not z.testzip()
        assert len(z.namelist()) == len(files) + 1
    print(
        len(files),
        "files,",
        dest.stat().st_size,
        "bytes,",
        hashlib.sha256(dest.read_bytes()).hexdigest(),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path)
    opt = p.parse_args()
    inventory = gather()
    print(collections.Counter(s.partition("/")[0] for s in inventory))
    if opt.out:
        if opt.out.suffix != ".zip" or opt.out.is_symlink():
            raise ValueError("Supply a new or regenerable local zip file")
        pack(inventory, opt.out)
