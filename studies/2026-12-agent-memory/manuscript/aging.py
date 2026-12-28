"""Fixed age and recency screens on the existing reviewed pair calendar."""

from .layout import data, link


def clock(b):
    b.page("ages", "Appendix   /   Time", "Would an expiry date help?")
    d = data("age-results")
    b.lead(
        "Some decisions stayed relevant for years. Others needed revision within weeks. Eliminating everything at 90 days would have hidden a larger fraction of continuing rules than of decisions to reconsider."
    )
    b.para(
        "We measured whole days from a change becoming available to a later request opening. Of the 19,398 eligible pairs in 48 projects, we reviewed the 1,924 reached by a read, a lookup or a path index. Older releases have had longer to be revisited. The later jobs can draw on more history."
    )
    table = []
    for lo, label in [
        (0, "Under 30 days"),
        (30, "30 to 89 days"),
        (90, "90 to 364 days"),
        (365, "A year or more"),
    ]:
        r = d["days"][str(lo)]
        table.append(
            [
                label,
                *[f"{r[k]['n']:,}" for k in ("all", "reviewed", "preserve", "revise")],
                r["preserve"]["jobs"],
            ]
        )
    b.grid(
        ["Age", "Eligible", "Reviewed", "Keep", "Revise", "Jobs with keep"],
        table,
        [110, 78, 78, 62, 58, 96],
        dy=19,
    )
    b.caption(
        "Elapsed time.",
        "Keep and Revise count relationships. The final column counts distinct later assignments with a continuing rule in the band. A job can appear in several bands. We have no labels for the unreviewed pairs.",
    )
    a = d["routes"]["reviewed"]["days"]["90"]
    assert [a["remove"], a["preserve"]["remove"], a["revise"]["remove"]] == [1442, 230, 33]
    assert all(
        r["preserve"]["remove"] * r["revise"]["n"] > r["revise"]["remove"] * r["preserve"]["n"]
        for key in d["routes"]
        for r in d["routes"][key]["omit"].values()
    )
    b.head("What a reader would lose")
    b.para(
        "At 90 days the screen removes 1,442 items, including 230 of 347 continuing rules (66%) and 33 of 64 choices to reconsider (52%). The ordering held after dropping each project. The last continuing rule would disappear for 137 of 212 jobs. Keeping only the five latest eligible integrations each time would cost 106 jobs their last such link."
    )
    b.para(
        "Among the 158 pointers actually returned on read, the same 90-day screen removes 81. It loses 24 of 53 continuing rules and 13 of 33 decisions to revisit. For regional lookup the losses are 136 of 195 and 29 of 52. This screens recorded results. Other items might replace those removed from a live system."
    )
    b.head("The two longest gaps")
    b.para(
        "In xarray, "
        + link("https://github.com/pydata/xarray/pull/3173", "value equality")
        + " still mattered in a "
        + link("https://github.com/pydata/xarray/pull/8797", "tokenization repair")
        + " 1,672 days later. Equal sentinels should yield the same token even after reconstruction. The later patch kept the existing expression, changing its annotation. This is a weak case for an extra note because the code already did the right thing."
    )
    b.para(
        "In dataclasses-jsonschema, the "
        + link("https://github.com/s-knibbs/dataclasses-jsonschema/pull/11", "schema for tuples")
        + " used one entry per position. After 1,245 days a "
        + link("https://github.com/s-knibbs/dataclasses-jsonschema/pull/183", "new requirement")
        + " called for one shared schema where the element types matched. Blindly keeping the old representation would give invalid OpenAPI."
    )
    b.note(
        "Of 239 earlier releases with a decision, 84 informed at least two later jobs. In 27, one relationship called for keeping an earlier choice and another for reconsidering one. Different parts of the same release can have different lifetimes."
    )
