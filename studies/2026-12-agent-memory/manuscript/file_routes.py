"""Keep projected placements distinct from actual returns at historical Git revisions."""

from .layout import data

LABEL = "Appendix   /   A decision about another file"


def outside(b):
    s = data("file-summary")
    x = s["full"]["separate"]
    assert [
        x[k]
        for k in (
            "n",
            "active",
            "steady",
            "one",
            "five",
            "read",
            "offered",
            "saved_neighbor",
            "saved_read",
        )
    ] == [199, 166, 166, 11, 30, 48, 16, 0, 3]
    b.page("outside", "13   /   Public histories", "When the next file is different")
    b.lead(
        "For 199 of 986 engineering references, the new patch and the old one shared no file path. Could a writer have known where to attach a warning? Could a reader find a better place to look?"
    )
    b.para(
        "In 32 cases none of the paths in the new patch had appeared yet. In one more, none was an ordinary file at the earlier integration. In 166 there was at least one later path that a writer could have used and that stayed available until the review. This is a generous test. The right text might have moved or disappeared."
    )
    b.grid(
        ["File association or Git result", "Earlier", "Later", "Total"],
        [
            ["Changes without a shared path", 154, 45, 199],
            ["At least one older file stayed available", 131, 35, 166],
            ["Writer predicts up to five extra paths", 27, 3, 30],
            ["Reader checks up to five extra paths", 40, 8, 48],
            ["Combined Git results at five", 4, 0, 4],
            ["Patch text alone at five", 43, 16, 59],
        ],
        [275, 72, 67, 68],
        dy=22,
        highlight=(2, 3),
    )
    b.caption(
        "Separate files only.",
        "We proposed paths using earlier edits that changed two files together [42]. The writer and reader rows assume a pointer for every cited source. They measure file reach without checking the contents of a single anchor. The Git rows rank changes and have no such filing advantage.",
    )
    b.head("A placement rule can succeed on the wrong assignments")
    b.para(
        "Our forward filing rule selected the old change for 16 of the 199 references. None of those 16 was among the 30 where the writer could predict a destination. Three were among the 48 where the reader could find the right file. The observed intersection matters more than multiplying two success rates. Zero here describes a particular sparse policy with few opportunities."
    )
    b.para(
        "The combined Git ranking favors candidates present on several lists. It often rewards shared paths. Reserving one of the five places for a separate-file patch match gained 33 citations and displaced 20 across all 986 cases. A better search baseline can change which records seem necessary."
    )
    b.note(
        "We added this diagnostic after seeing the path differences. Earlier and later refer to 2021–2025 and the available portion of 2026. These are references to earlier work. They do not count failures to use that work."
    )


def calendar(b):
    t = data("file-calendar")["total"]
    a = data("file-summary")
    assert (t["operations"], t["paths"], t["checked_sites"]) == (1308681, 144012, 13627)
    b.page("file-calendar", LABEL, "A file’s lifetime and its neighbors")
    b.lead(
        "If a program changes today, its documentation might need to change next month. A writer can predict that destination when filing. A reader can wait for the documentation assignment and use the more recent history."
    )
    b.para(
        "We replayed all 240,651 mainline revisions in the 78 pinned projects. The ledger contains 1,308,681 operations on 144,012 project paths, with file modes, hashed names and first-parent order. We checked the ending trees and the inputs to 13,627 recorded historical observations. We treated a move as a deletion and an addition."
    )
    b.head("One association score, two times of observation")
    b.para(
        "Following work on predicting changes from version histories [42], we looked back 1,024 positions within the project. We omitted roots and edits spanning more than 20 paths. Two ordinary files had to change together at least twice. We divided the count together by the number of observations with either, using only the preceding history. Each outside file got its best score against any input file. More shared edits and then path digests broke ties."
    )
    b.para(
        "At integration we attached the record to all surviving ordinary files of that change, then optionally to one or five more. At review the basic query covered every changed file on the parent. The reader alternative used only original attachments and also queried up to five other files. A file stops carrying the record on deletion or loss of ordinary status. Recreating a path does not restore a record, although past edits can still affect the score."
    )
    b.grid(
        ["If every cited source were saved", "Cases", "Original", "+1", "+5", "Read five"],
        [
            [label, z["n"], z["base"], z["one"], z["five"], z["read"]]
            for label, period, group in [
                ("2021–2025", "past", "all"),
                ("2026", "recent", "all"),
                ("Both outside Django", "full", "other"),
                ("Old point returned", "full", "used"),
                ("Old point, separate files", "full", "used_separate"),
            ]
            for z in [a[period][group]]
        ],
        [198, 57, 66, 46, 46, 69],
        dy=19,
        highlight=(4,),
    )
    b.caption(
        "Potential delivery.",
        "The two plus columns add files at integration. On the 199 separate-file references, 24 reached the target only by expanding at review and six only by expanding at integration. Another 24 succeeded either way. A second implementation checked every tested prediction by enumerating the earlier events again.",
    )


def volume(b):
    r = data("file-summary")
    b.page("file-volume", LABEL, "What happens to the queue?")
    b.lead(
        "The forward rule selected 5,139 releases. Adding up to five addresses to each produced 22,453 extra links. It brought back no additional cited change across 986 known references."
    )
    body = []
    for k, label in (
        ("base", "Changed files"),
        ("one", "One extra at filing"),
        ("five", "Five extra at filing"),
        ("read", "Five extra at review"),
    ):
        z = r["volumes"][k]
        y = r["full"]["all"][k + "_filed"]
        body.append(
            [
                label,
                f"{r['filing'][k]['total']:,}",
                f"{z['total']:,}",
                z["middle"],
                z["p90"],
                y["target"],
                y["five"],
            ]
        )
    b.grid(
        ["Policy", "Links", "Returns", "Median", "90th", "Found", "At five"],
        body,
        [139, 61, 66, 58, 48, 55, 55],
        dy=23,
        highlight=(0, 3),
    )
    b.caption(
        "Two denominators.",
        "Links count placements. Returns, median and 90th percentile count distinct records per review across all 23,979 mainline changes in the available portion of 2026. Found counts the developer’s cited change among all returned records on the 986 references from both periods. At five keeps just the five most recent records.",
    )
    b.para(
        "On 13,366 of the 23,979 reviews the extra links added at least one candidate. Ordinary addresses gave a nonempty list on 18,131 changes. The five extra locations took this to 18,936. We lack a relevance label for most returns. A long list need not interrupt anyone unless a client chooses to show it."
    )
    b.head("Taking the additional work at read time")
    b.para(
        "Expanding at review found three additional citations. The new list took 87,437 additional file checks and returned 238,444 extra records in the 2026 traffic. Its median list had eight entries. Restricting the known references to the latest five returned changes gave 62 hits against 74 for the original addresses."
    )
    b.para(
        "This index grants broad file delivery even after an edit changes every line. We used the same eligibility scores and registration dates for comparison. All newly reached references came from the earlier period. A current user need not know that a file had other related changes, let alone which record in that file should guide an edit."
    )
    b.note(
        "These are counts from a proposed index of whole files. m3m can register a more specific selection or decline it, report a moved span or a broken anchor, and bring back other linked claims. We return to the actual command after testing a second way to find another file."
    )


def search(b):
    d = data("file-summary")
    b.page("file-reserve", LABEL, "Keeping a place for a different file")
    b.lead(
        "Patch search and our combined list found nearly the same number of cited changes at five. They disagreed on 269 cases. Patch search was far more likely to find work with no shared path."
    )
    labels = [
        ("Recent path history", "history"),
        ("Nearby line attribution", "nearby"),
        ("Earlier messages", "text"),
        ("Earlier patches", "patch"),
        ("Four lists combined", "git"),
        ("Reserve a patch match", "reserve_patch"),
        ("Reserve a file pointer", "reserve_file"),
        ("Union of four top fives", "union"),
    ]
    body = []
    for label, k in labels:
        z = d["full"]["all"][k]
        body.append(
            [
                label,
                z["hit"],
                z["gain"],
                z["loss"],
                d["full"]["separate"][k]["hit"],
                d["full"]["used"][k]["hit"],
            ]
        )
    b.grid(
        ["Retrieval method", "Hit", "Gain", "Loss", "Separate", "Old point"],
        body,
        [184, 51, 50, 50, 70, 77],
        dy=21,
        highlight=(4, 5),
    )
    b.caption(
        "Gains and losses against the combined list.",
        "Hit counts all 986. Separate counts the 199 with no common path. Old point counts the 197 whose earlier statement was sustained or qualified. The union cost a median of 15.5 distinct changes. The other lists have at most five places.",
    )
    b.para(
        "For the first reservation we took the highest of the five patch matches with no shared path and no place in the current five. If one existed it took the last place. For the other, we gave that place to the newest such pointer returned by the forward index with up to five extra locations. We used the later edit and never its message."
    )
    b.para(
        "Reserving a patch match improved 452 to 461 in the earlier period and 154 to 158 later. Excluding Django it gained 14 and lost seven. Among the 197 old points, it gained ten and lost four. Appending instead of replacing would have brought 639 citations into reach, with 633 additional candidate readings overall."
    )
    b.note(
        "Reserving a file pointer changed 553 lists. It displaced 19 citations without adding one. This is a warning against unconditional priority for such pointers. Keeping ordinary search available preserves useful competition for an old suggestion."
    )
