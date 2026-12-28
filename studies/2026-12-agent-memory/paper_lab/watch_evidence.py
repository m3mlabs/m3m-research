"""Check and hash every cited observation in the project maintenance histories."""

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from review.upkeep_frame import P, sha
from review.upkeep_labels import labels

from .other_witnesses import patch
from .score import lines
from .watch_history import delta, read


def cited_lines():
    repos = {k: r for k, r, _ in repositories(RAW)}
    for t, d, flags, state, note in labels():
        repo = repos[t["project"]]
        for pos, entry in sorted(flags.items()):
            v = d["events" if entry["path"] else "outside"][entry["ordinal"] - 1]
            assert v["pos"] == pos
            rev = v["rev"]
            key = entry["source"]
            if key == "m":
                raw = git(repo, "show", "--no-notes", "-s", "--format=%B", rev)
                doc = raw.decode("utf8", "replace").replace("\r", "").split("\n")
            elif key == "d":
                raw = delta(repo, v["prev"], rev, t["path"])
                assert sha(raw) == v["digest"]
                doc = raw.split("\n")
            elif key == "f":
                doc = read(repo, t, rev, v["new"])
            else:
                assert key == "a"
                doc = patch(repo, v["prev"], rev)[1].split("\n")
            excerpt = doc[entry["line"] - 1]
            assert excerpt.strip()
            yield dict(**entry, extent=len(doc), hash=sha(excerpt))


if __name__ == "__main__":
    lines(P / "upkeep-evidence.jsonl", cited_lines())
