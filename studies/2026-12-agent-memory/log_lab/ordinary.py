"""An ordinary earlier assessment, no invitation to consider a mem and no new link."""

import os
from pathlib import Path

from field_lab.history import digest, git, show
from forward_lab.write import common
from native_lab.bundle import require

from .archive import CASE, MODELS, rank, retrieval, review_file, worklog
from .frame import ROOT, emit
from .trials import collect, fingerprint, inputs


def entire(repo, parent):
    log = git(
        repo,
        "log",
        "--format=%x1e%H%x1f%B",
        "--name-only",
        "--diff-merges=first-parent",
        "--no-renames",
        parent,
    )
    docs = dict(x.split("\x1f", 1) for x in log.decode(errors="replace").split("\x1e")[1:])
    require(len(docs) == int(show(repo, "rev-list", "--count", parent)), "Missing history")
    return docs


def audit(task, docs, commit, review):
    order = rank(task["request"], docs)
    positions = {k: j for j, (k, _) in enumerate(order, 1)}
    return dict(
        n=len(order),
        commit=positions.get(commit),
        review=positions.get(review),
        leaders=[[k, round(v, 6)] for k, v in order[:3]],
    )


def inputs_ordinary(a):
    tasks, mapping, invited, _ = inputs(a)
    t = tasks[CASE]
    repo = a.source / "click.git"
    original = mapping[CASE, "usual"]
    require(original["initial"] == original["after"] and not original["events"], "Writer changed store")
    # Worklog expects one chosen review per origin under the 'asked' key.
    ordinary = worklog(repo, {(i, "asked"): r for (i, k), r in mapping.items() if k == "usual"}, t)
    index = retrieval(t, ordinary)
    name = review_file(original)
    target = original["snapshot"]["commit"]
    require(index["body"] == original["answer"] + "\n" and index["ranking"][0]["path"] == name, "Ranking")
    history = entire(repo, t["parent"])

    def test(d):
        return audit(t, d, target, name)

    result = dict(git=test(history))
    for label, files in [("ordinary", ordinary), ("invited", invited)]:
        reviews = {p: v for p, v in files.items() if p.endswith("/review.txt")}
        sessions = {p: v for p, v in files.items() if p.endswith("/session.txt")}
        result[label] = dict(
            reviews=test(reviews),
            worklog=test(files),
            git_reviews=test(history | reviews),
            all=test(history | reviews | sessions),
        )
    require(result["ordinary"]["all"]["review"] == 1, "Top ordinary review changed")
    return (tasks, mapping, ordinary, index), result


def main():
    p = common()
    p.add_argument("--stores", type=lambda s: Path(s).resolve(), required=True)
    p.add_argument("--python", type=lambda s: Path(s).absolute(), required=True)
    p.add_argument("--model", choices=MODELS)
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    os.umask(0o077)
    args, ranking = inputs_ordinary(a)
    emit("ranking", ranking, not a.prepare)
    if a.prepare or a.verify:
        print(ranking["git"], ranking["ordinary"]["all"])
        return
    if not a.model:
        p.error("Choose --model, --prepare or --verify")
    fp = fingerprint(a)
    for name in ["log_lab/ordinary.py", "notes/logs-ordinary.md", "results/logs-ranking.json"]:
        fp[name] = digest((ROOT / name).read_bytes())
    for k in [1, 2]:
        collect(a, k, (CASE, "ranked", k - 1), *args, fp)


if __name__ == "__main__":
    main()
