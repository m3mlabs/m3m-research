"""Replaying the same searches with a full worktree and explicit address states."""

from .layout import data


def differences(b):
    d = data("address-results")
    assert not d["sparse"]["differences"] and not d["single"]["state_differences"]
    assert d["review"]["all"]["locate_failed"] == 1095 and d["review"]["same"]["groups"] == {
        "moved": 26
    }
    b.page("addresses", "Appendix   /   Upkeep", "The text moved. Is the rule still there?")
    b.lead(
        "A record can point to the wrong address and still find exactly the right text. We learned this when the same Xarray revision gave a different answer about whether a passage had changed."
    )
    b.para(
        "An earlier link to line 185 of core/weighted.py followed the file to computation/weighted.py. In a reduced checkout the new file was absent. Adding just that path restored the finding of unchanged text. All three checkouts still raised the record at review."
    )
    b.head("A check on all 952 openings")
    b.para(
        "The original calendar used sparse checkouts with enough files to repeat the selected reads. We reran both linking policies first in that setting, where every recorded counter and probe matched, and then with the complete trees. We separated relocated text from missing, broken and ambiguous selections."
    )
    table = []
    for display, key in [("First", "first"), ("Up to eight", "wider")]:
        cmp = d["contrast"][key]
        assert all(cmp["measures"][k + "_regions"] == 0 for k in ("read", "lookup", "startup"))
        for label, name in [("Sparse", "sparse"), ("Full", "full")]:
            m = d[name]["metrics"]
            r = m[key]
            table.append(
                [
                    display,
                    label,
                    *[
                        f"{n:,}"
                        for n in (
                            r["n"],
                            r["unsettled"],
                            r["locate_failed"],
                            r["groups"]["moved"],
                            m[key + "_full"]["n"],
                        )
                    ],
                ]
            )
    b.grid(
        ["Locations", "Tree", "Pairs", "Unsettled", "Gap", "Move only", "File hits"],
        table,
        [81, 52, 61, 76, 57, 84, 71],
        align="llrrrrr",
        dy=22,
        highlight=(1, 3),
    )
    b.caption(
        "One earlier record at one later opening.",
        "Unsettled includes any move or gap. Gap means at least one passage could not be located. Move only means all were located with at least one at a new address. File hits count returns on whole-file lookup, including records with gaps.",
    )
    b.head("What changed for the reader?")
    b.para(
        "Across 1,419 reading locations, automatic returns and explicit range lookups gave identical sets under each policy. Whole-file lookup lost seven returns across both policies and added none. In all seven a selection that had looked like a move became ambiguous. Six concern the same earlier release in Clap. Warnings and text lengths can still differ."
    )
    b.para(
        "We separately repeated confirmed review at integration. Of 1,128 warnings with unsettled addresses, 1,095 had a gap and 33 only a move. Review called 26 of the 33 unchanged. In 46 of the 55 cases where a decision needed revision there was a gap. No location status by itself tells us whether the recommendation is still sound."
    )
    b.note(
        "This audit follows a discrepancy in a second replay. Raw tables preserve the previous field name unresolved for all unsettled locations. The address-results file separates them. Each plus sign in the side records means that the passage itself also changed."
    )
