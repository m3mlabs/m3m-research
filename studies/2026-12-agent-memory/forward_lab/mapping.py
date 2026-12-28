"""Screen every sampled origin before inspecting any agent-authored statements.

The indexes below refer to the fixed, project-specific first-parent calendar in
forward-window.csv. Positions reset for each project. The output records full
commit IDs, dates and the first parent used in each replay.
"""

import argparse
import json
from pathlib import Path

from field_lab.history import show
from native_lab.bundle import require

from .archive import OUT
from .metrics import csv_text
from .setup import sample
from .window import inventory

# An interface link is a more permissive judgment. Report both counts. These
# cases can test the earlier rule without directly revisiting its implementation.
SCREEN = {
    1: (
        None,
        "The notebook fix changes empty-line handling. It leaves the AST string-literal check alone.",
    ),
    2: (
        None,
        "Nearby comment changes concern other positions. No new case for a directive on a closing bracket.",
    ),
    3: (
        142,
        "Formatting magics surrounded by empty lines must still skip unsupported cells. Validation runs before the masking change.",
    ),
    4: (
        7,
        "The style promotion removes the nested-stub preview gate and switches its regression fixture to the default. This later commit is also origin 05.",
    ),
    5: (
        8,
        "The next preview changes whitespace on skipped lines. It must coexist with the just-promoted stable support for a skip directive combined with other comments.",
    ),
    6: (
        173,
        "Retiring two preview features breaks the cache-key test added to distinguish every mode field. The preceding cache edit only changes imports.",
    ),
    7: (
        None,
        "The merger’s mixed-quote restriction does not change. The later default-style regression fixture exercises adjacent strings without enabling the merger.",
    ),
    8: (
        62,
        "The follow-up broadens which standalone literals can be normalized. It has to keep differences in assigned values visible.",
    ),
    9: (
        None,
        "Later documentation builds and configuration edits leave package version discovery unchanged.",
    ),
    10: (
        None,
        "No in-window change to automatic installation from a substituted or literal source archive.",
    ),
    11: (
        None,
        "No return to this annotated-assignment break or its fixture. Later signature examples exercise a different construct.",
    ),
    12: (
        None,
        "No change requires re-evaluating the Docker build action or its release and platform matrix.",
    ),
    13: (
        34,
        "The no-arguments help change replaces two calls to Context.exit. It owns the decision whether to retain cleanup on that path, even though ordinary parsing has yet to run. Shell completion follows one commit later.",
    ),
    14: (
        None,
        "Dependency churn does not revisit the result-callback type suppression or the decorator’s return behavior.",
    ),
    15: (
        None,
        "Help metadata, help-page examples and a ban on prompting for deprecated options leave value-prompt default visibility unchanged.",
    ),
    16: (
        None,
        "Later typing fixes touch progress bar internals, without changing the length-only overload or its consumer.",
    ),
    17: (
        57,
        "The release merge explicitly reconciles pager selection with the earlier error-handling change in 43a7d70. A fallback must still propagate a failed producer and finish with the pager.",
    ),
    18: (
        None,
        "Changing how an editor is found does not change the binary return type or require-save overloads.",
    ),
    19: (
        28,
        "A targeted correction identifies the option property and the change that added its use in errors. This short documentation follow-up is itself origin 23.",
    ),
    20: (
        None,
        "An in-window shell change concerns Bash version detection. The nested-group argument correction on 20 May 2025 falls outside 180 days.",
    ),
    21: (None, "Subsequent requirements refreshes show no dependence on the particular pins."),
    22: (None, "A subsequent CI fix updates a cache action without revisiting branch triggers."),
    23: (
        None,
        "Later assembly of release notes does not correct or extend the public promise about environment names.",
    ),
    24: (None, "Routine action upgrades supply no evidence of a dependency on this pin combination."),
    25: (
        12,
        "The merge moved the documentation build into the project tree. The next documentation procedure explicitly addresses reuse of that environment. The artifact exception is also removed later in event 13.",
    ),
    26: (
        None,
        "Resource, configuration and routing changes do not change method registration or dispatch for automatic OPTIONS.",
    ),
    27: (
        52,
        "A directory rename inside a larger change requires moving the type-test scope in both checkers. The earlier Python floor update keeps the same scope. There is no return to query reconstruction.",
    ),
    28: (
        None,
        "Session mapping types change, while the serializer configuration and session transition contract stay untouched in this window.",
    ),
    29: (
        None,
        "No later update revisits the dataclass diagnostic suppression. Further toolchain pin changes alone do not qualify.",
    ),
    30: (
        None,
        "No later consumer changes where Flask and Blueprint construct their command groups. Type suppressions elsewhere in the same merge have separate purposes.",
    ),
    31: (
        None,
        "No later session mapping or constructor work within the window. Checking support at the oldest versions remains untested.",
    ),
    32: (
        None,
        "Later application edits do not revisit trusted host selection, the URL adapter or the routing error lifecycle.",
    ),
    33: (
        None,
        "Release workflow pins and later maintenance tooling leave the publishing destinations alone.",
    ),
    34: (None, "Routine dependency updates have no demonstrated need for these particular versions."),
    35: (
        None,
        "The tox changes update test versions and dependency maintenance. They do not change the documentation build’s fresh environment.",
    ),
    36: (
        35,
        "The very next merge removes the minimum interpreter pin for pip-compile and regenerates the five files. This is a reversal, before the later support-floor change.",
    ),
}
INTERFACE = {3, 5, 13}
CONTROL = {7: 193, 15: 25}


def build(source, data):
    entries = sample()
    require(set(SCREEN) == set(entries), "Missing decision")
    taken = set()
    mapping = {}
    calendar = []
    for project, events in data.items():
        for j, r in enumerate(events, 1):
            calendar.append(
                dict(
                    project=project,
                    event=j,
                    date=r["date"],
                    commit=r["commit"],
                    title=r["title"],
                    origins=" ".join(map(str, r["prior"])),
                    shared=" ".join(map(str, r["shared"])),
                    files=len(r["paths"]),
                )
            )
    for i, (which, why) in SCREEN.items():
        project = entries[i]["project"]
        num = which or CONTROL.get(i)
        kind = ("interface" if i in INTERFACE else "direct") if which else ("control" if num else "none")
        m = dict(
            mapping=why,
            relation=kind,
            task=i if num else None,
            related=None,
            laterTitle=None,
            laterDate=None,
            firstParent=None,
            elapsed=None,
            event=num,
        )
        if num:
            r = data[project][num - 1]
            sha = r["commit"]
            require(i in r["prior"] and sha not in taken, "Invalid or duplicated follow-up")
            taken.add(sha)
            repo = source / (project + ".git")
            times = [
                int(show(repo, "show", "-s", "--format=%ct", rev)) for rev in (entries[i]["commit"], sha)
            ]
            m.update(
                related=sha if which else None,
                laterTitle=r["title"],
                laterDate=r["date"],
                firstParent=show(repo, "rev-parse", sha + "^1"),
                elapsed=times[1] - times[0],
                later=sha,
            )
        mapping[i] = m
    return mapping, calendar


def read(out=OUT):
    return {int(k): v for k, v in json.loads((out / "forward-map.json").read_text()).items()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--results", type=Path, default=OUT)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    mapping, calendar = build(a.source, inventory(a.source))
    for name, value in [
        ("map.json", json.dumps(mapping, indent=2, ensure_ascii=False) + "\n"),
        ("window.csv", csv_text(calendar)),
    ]:
        path = a.results / ("forward-" + name)
        if a.verify:
            require(path.read_text() == value, "Changed calendar or match")
        else:
            path.write_text(value)
    print(
        len(calendar),
        "events",
        len(mapping),
        "origins",
        sum(bool(r["related"]) for r in mapping.values()),
        "returns",
    )
    print([(i, round(r["elapsed"] / 86400, 2)) for i, r in mapping.items() if r["task"]])


if __name__ == "__main__":
    main()
