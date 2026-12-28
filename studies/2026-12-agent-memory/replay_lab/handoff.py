"""Script a handoff on held-aside history. No agent outcomes or serving credentials are logged."""

import argparse
import json
import tempfile
from pathlib import Path

from field_lab.history import git
from native_lab.world import command, isolated, service

from .session import checkout
from .sources import HERE, RAW, repositories
from .timeline import load

SOURCE = "mpmath/libmp/libmpf.py"
OLD = (
    "Percent output scales once before fixed-point rounding. If formatting changes, check that "
    "scaling still precedes rounding, especially when rounding adds a digit. See mpmath issue 837."
)
NEW = (
    "Scale percent values once when selecting fixed point. The common formatter handles rounding for "
    "other formats too. Recheck mpmath issues 837 and 858 together when changing precision."
)


def setup(raw, root):
    origin = next(p for name, p, _ in repositories(raw) if name == "mpmath/mpmath")
    rows = {r["id"]: r for r in load(raw)}
    result = []
    for n in (847, 859, 881):
        r = rows[f"mpmath__mpmath-{n}"]
        rev = r["base"] if n == 881 else r["landing"]
        dest = root / str(n)
        checkout(origin, dest, rev)
        git(dest, "remote", "add", "origin", "https://example.invalid/public/mpmath.git")
        lines = (dest / SOURCE).read_text().splitlines()
        (line,) = [j + 1 for j, s in enumerate(lines) if "from_int(100)" in s and "mpf_mul" in s]
        result.append((dest, line))
    return result


def check(raw, cli, server):
    with tempfile.TemporaryDirectory(prefix="replay-service-") as d:
        root = Path(d).resolve()
        stages = setup(raw, root)

        def run(repair):
            case = root / ("changed" if repair else "unchanged")
            with service(case / "server", server) as (url, identities):

                def connect(i):
                    repo, _ = stages[i]
                    env = isolated(case / ("replica-" + str(i)))
                    token = identities["observer" if i == 1 else "editor"]
                    command(repo, dict(env, M3M_SERVICE_TOKEN=token), cli, "init", "--service", url)

                    def call(*args):
                        data = json.loads(command(repo, env, cli, *args, "--json"))
                        if data.get("pending"):
                            raise ValueError("Unsettled service write")
                        return data

                    return call

                writer = connect(0)
                saved = writer("link", f"{SOURCE}:{stages[0][1]}", "--reason", OLD)
                maintainer = connect(1)
                (site,) = maintainer("lookup", SOURCE)["sites"]
                (prior,) = site["raises"]
                at = site["at"]
                if (
                    prior["id"] != saved["id"]
                    or prior["reason"] != OLD
                    or at["resolution"] != "broken"
                    or at["candidate"]["start"] != stages[1][1]
                ):
                    raise ValueError("Unexpected anchor state")
                current = prior
                if repair:
                    current = maintainer(
                        "link",
                        f"{SOURCE}:{stages[1][1]}",
                        "--reason",
                        NEW,
                        "--replaces",
                        prior["id"],
                        "--expect",
                        prior["token"],
                    )
                reader = connect(2)
                matches = reader("lookup", f"{SOURCE}:{stages[2][1]}")["sites"]
                (site,) = reader("lookup", SOURCE)["sites"]
                (mem,) = site["raises"]
                if mem["id"] != current["id"] or mem["reason"] != (NEW if repair else OLD):
                    raise ValueError("A fresh replica did not receive the chosen state")
                if repair and (
                    site["at"]["start"] != stages[2][1]
                    or not matches
                    or site["at"]["resolution"] == "broken"
                ):
                    raise ValueError("No live replacement")
                return dict(
                    middle=at["resolution"],
                    suggested=at["candidate"]["start"],
                    final=site["at"]["resolution"],
                    targeted_sites=len(matches),
                    tier=mem["tier"],
                )

        return dict(
            version=command(root, isolated(root / "version"), cli, "--version").strip(),
            lines=[n for p, n in stages],
            original=run(False),
            updated=run(True),
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--raw", type=Path, default=RAW)
    parser.add_argument("--cli", type=Path, required=True)
    parser.add_argument(
        "--server", type=Path, default=HERE.parent / ".cache/native-0.1.2/target/debug/m3m-server"
    )
    args = parser.parse_args()
    result = check(args.raw, args.cli.resolve(), args.server.resolve())
    (args.raw / "handoff.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))
