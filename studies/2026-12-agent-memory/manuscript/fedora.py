"""A real incident in mkosi, selected with knowledge of the attempted repairs."""

import json
from functools import lru_cache

from .layout import DATA, HEAVY, INK, LIGHT, MONO, SANS, TW, WARM, WHITE, L, data, link, rows

HOME = "https://github.com/systemd/mkosi/"


@lru_cache(maxsize=2)
def catalog(key):
    return {
        s["pos"]: s
        for s in map(json.loads, (DATA / ("fedora-" + key + ".jsonl")).read_text().splitlines())
    }


def commit(i, label, branch=False):
    r = catalog("branches")[i]
    return link(HOME + "commit/" + r["contribution" if branch else "rev"], label)


def part(i, key, label):
    r = catalog("versions")[i]
    k, line, _ = r["cites"][key]
    path = (
        "mkosi/distributions/fedora.py",
        "mkosi/distribution/fedora.py",
        "mkosi/installer/dnf.py",
    )[k]
    return link(f"{HOME}blob/{r['rev']}/{path}#L{line}", label)


def timeline(b):
    intervals = data("fedora-results")["intervals"]
    assert [v["integrations"] for v in intervals] == [16, 70, 42]
    y = b.y + 5
    b.text(L, y + 9, "The second departure from the rule", HEAVY, 9.7, INK)
    b.text(L + TW, y + 9, "JANUARY  2024", MONO, 8.3, INK, "right")
    w = TW * 28 / 70
    b.rect(L, y + 19, w, 27, WARM)
    b.rect(L + w, y + 19, TW - w, 27, LIGHT)
    b.text(L + 10, y + 36, "28 integrations with explicit true", HEAVY, 9.1, WHITE, limit=w - 15)
    b.text(
        L + w + 10, y + 36, "42 integrations with implicit true", HEAVY, 9.1, INK, limit=TW - w - 15
    )
    for x, d, align in [
        (L, "8 Jan   /   Cleanup", "left"),
        (L + w, "15 Jan   /   First fix", "middle"),
        (L + TW, "31 Jan   /   Explicit false", "right"),
    ]:
        b.text(x, y + 61, d, SANS, 8.6, INK, align)
    b.y = y + 68


def main(b):
    b.page("fedora-example", "13   /   Knowledge across sessions", "The default survived the fix")
    b.lead(
        f"In January 2024, a developer {commit(1724, 'removed an argument')} to stop requesting extra metadata for Fedora packages. We initially credited the fix. Then we read the {part(1724, 'default', 'function it called')}. Omitting the argument still requested the metadata."
    )
    b.para(
        f"The mkosi team had {commit(1134, 'recorded a reason')} eight months earlier. A change in glibc meant the team could avoid forcing the download of file lists on Fedora 38 and later. A subsequent edit reversed the version test. A {commit(1262, 'correction')} restored it but left a {part(1262, 'todo', 'comment')} that called for the opposite behavior once Fedora 37 reached end of life."
    )
    b.para(
        f"A {commit(1696, 'cleanup', True)} enacted the comment. The next fix dropped the explicit true. The old default continued to apply until another {commit(1766, 'change', True)} passed false. In the diagram, each integration is one step along the main branch."
    )
    timeline(b)
    b.caption(
        "What the code would request.",
        "We traced ordinary DNF5 installation with a new configuration file. We checked every change to caller and helper, including a move. A request in the program does not show that anybody ran it or downloaded extra bytes.",
    )
    b.head("The reason was easy to find with the right question")
    b.para(
        "At the parent of both departures, both attempted corrections and the eventual restoration, searching Git messages for the term filelists always ranked the original explanation in the first three. Searching additions and deletions for that same word missed it five times. The original patch changed the condition surrounding an existing option."
    )
    b.para(
        "A record we linked to the original condition raised a new warning on the first departure. It was still warning on the second. Moving it after reviewing the repair gave a new signal on the second departure too. That can matter to a reviewer who ignores persistent warnings."
    )
    b.head("A check the record could prompt")
    b.para(
        "Follow the Fedora caller into the DNF helper. For release 38 and later, a fresh configuration should omit the file list request because glibc supplies ldconfig. If the caller omits the argument, check its default in the helper. That final sentence uses hindsight. Our replayed note contained only the choice, its reason and the source commit."
    )
    b.note(
        "This case was selected for its mistakes. We have no evidence that the developers searched, lacked access to the reason or would have acted differently with a memory. Appendix X6 includes the correction to our first reading, timings, search ranks and source locations."
    )


def conditions(b):
    b.page("fedora-conditions", "Appendix   /   systemd/mkosi", "From an argument to an option")
    d = data("fedora-results")
    numbers = {int(t["pos"]): t for t in rows("fedora-timeline")}
    b.lead(
        "We reconstructed a narrow decision. If this installation reaches the file list option on Fedora under DNF5, will this code add it? We held the release number at each of three integer values and changed only the version of the code."
    )
    labels = [
        "Negated minimum of 38",
        "Minimum of 38",
        "Maximum of 37",
        "Explicit true",
        "Argument omitted",
        "Explicit false",
    ]
    table = []
    for i, label in zip(d["starts"], labels, strict=True):
        v = numbers[i]
        table.append(
            [
                f"{i:,}",
                v["utc"][:10],
                label,
                *["Yes" if v[k] == "1" else "No" for k in ("f37", "f38", "f39")],
            ]
        )
    b.grid(
        ["Position", "Date, UTC", "Controlling test", "F37", "F38", "F39"],
        table,
        [69, 88, 172, 51, 51, 51],
        dy=21,
        align="rllrrr",
        highlight=(4,),
    )
    b.caption(
        "Every change to the controlling expression.",
        "Position counts first-parent commits starting at zero. F37 is a diagnostic input even after support ended. Our rule concerns 38 and above. A later false for all three is compatible with that narrower rule.",
    )
    b.para(
        f"The {part(1134, 'guard', 'initial guard')} ruled out Fedora at or above 38. The {commit(1246, 'distribution refactor', True)} put that positive condition into the argument without its negation. After 16 integrations, just over ten days, the {part(1262, 'argument', 'corrected call')} limited requests to release 37 and below. The comment immediately above it invited passing true later."
    )
    b.para(
        f"The second departure arrived in a {commit(1696, 'merge about Debian CI')}. The code {part(1696, 'argument', 'passed true')}. On 15 January the {part(1724, 'caller', 'caller')} removed the keyword. The {part(1724, 'default', 'parameter default')} remained true, and the {part(1724, 'guard', 'guard')} still checked that parameter. After 16 more days, a {commit(1766, 'merge about caching')} included a {part(1766, 'argument', 'false argument')}. The {part(1766, 'default', 'new method')} still defaulted to true."
    )
    assert [d[k] for k in ("integrations", "versions", "checkpoints", "violations")] == [
        2244,
        185,
        162,
        86,
    ]
    b.para(
        "We checked syntax and line digests for 185 file versions across 162 checkpoints from position 1,134 through 3,377. No version was unrecognized. The two intervals cover 86 of 2,244 states. Adjacent commits can inherit identical code. These observations describe two events."
    )
    b.head("Checking that the default matters")
    b.para(
        "We changed the parsed representation of the January 15 call in memory. Supplying an explicit false made all three results negative. In a separate check, changing the helper’s default made the verifier stop, as intended. It accepts only the specific syntax and defaults seen in these files."
    )
    b.note(
        "The earlier description of visit 52 in channel-returns.tsv was mistaken about behavior. It remains available beside the correction in upkeep.tsv. Static checks exclude existing configurations, nonnumeric releases, other package managers, dependency behavior and actual downloads."
    )


def search(b):
    b.page("fedora-finding", "Appendix   /   systemd/mkosi", "Which search led back to the rule?")
    b.lead(
        "The original decision was 562 integrations old when the code began to match the comment. The most recent file list correction contained both the right condition and the conflicting instruction."
    )
    logs = [r for r in rows("fedora-ranks") if r["target"] == "1134"]
    d = data("fedora-results")["original_ranks"]
    assert d["first"] == d["all_messages"] == [1, 1, 2, 2, 3] and not any(d["changes"])
    table = []
    for name, r in zip(
        ["First inversion", "First correction", "Cleanup", "Argument omitted", "Explicit false"],
        logs,
        strict=True,
    ):
        table.append(
            [
                name,
                r["all_prior"],
                r["paths"],
                r["changes"] if int(r["changes"]) else "—",
                r["first"],
                "Yes" if r["normal_blame"] else "No",
            ]
        )
    b.grid(
        ["Before the change", "All", "Files", "Diff term", "Message", "Line"],
        table,
        [157, 56, 59, 78, 77, 55],
        dy=22,
        highlight=(2,),
    )
    b.caption(
        "Ranks of the original commit, starting at one.",
        "All includes every earlier first-parent change. Files keeps changes to caller and helper paths. Diff term uses Git’s -Gfilelists on those paths. Message searches subject and body, ignoring case. Including all reachable branches gives the same message ranks. Line asks if attribution on an inspected line led directly to the original commit.",
    )
    b.head("What the alternatives cost")
    b.para(
        f"Before the first departure, line attribution on the condition identified the {commit(1134, 'decision')}. On the option itself it identified the {link(HOME + 'commit/04983128e59630c4227557573d7a69796911d5d1', 'older instruction')} to request file lists. Before the second, attribution of the comment identified the {commit(1262, 'first correction')}. Its message contradicted the instruction in the comment. A refactor had since taken ownership of the call line."
    )
    b.para(
        "We supplied the search term for this example. In the larger exercise, an automatic query using the later patch ranked the original change 69th on the first departure and tenth on the second in the combined list. In the first-parent message search it received no score on the first and ranked 40th on the second."
    )
    b.para(
        "The rule would be useful as a test. Exercise the same metadata-writing path for adjacent releases, including the case where no argument is passed. A memory that records why the threshold exists can direct a reviewer to this test. It cannot by itself establish what the current helper does."
    )
    b.note(
        "The exact versions and branch relationships are in fedora-versions.jsonl and fedora-branches.jsonl. The ledger keeps line addresses and hashes. fedora-search.jsonl includes both ordinary and first-parent attribution. We never ran these historical programs."
    )
