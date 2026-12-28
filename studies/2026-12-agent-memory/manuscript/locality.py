"""A lookup of a region need not match a region."""

from collections import Counter

from .integration import LABEL
from .layout import rows


def checks():
    pairs = rows("local-queries")
    assert len(pairs) == sum(int(r["saved"]) for r in pairs) == 604
    assert len({r["earlier"] for r in pairs}) == 214
    assert len({r["project"] for r in pairs}) == 38
    for r in pairs:
        assert (r["state"] == "resolved") == bool(int(r["original_state"]))
        assert r["drift"] == r["original_drift"]
        assert r["probes"] == r["controls"] == r["old_full"] == r["far_full"]
        for ch in ("read", "lookup", "full", "mention", "opening"):
            assert r["old_" + ch] == r["alone_" + ch]
    return pairs


def totals(group):
    return [
        len(group),
        *(
            sum(int(r[k]) for r in group)
            for k in ("drift", "probes", "old_lookup", "far_lookup", "old_read", "far_read")
        ),
    ]


def locations(b):
    b.page("single-note", LABEL, "Did the lines make a difference?")
    d = checks()
    at = [r for r in d if int(r["old_lookup"])]
    both = [r for r in at if int(r["far_lookup"])]
    assert [len(at), len(both)] == [427, 397]
    assert Counter(r["state"] for r in both) == dict(resolved=3, broken=382, moved=6, ambiguous=6)
    b.lead(
        "On 397 of the 427 pairs found by explicit lookup near the issue, asking about a different part of the same file returned the very same record."
    )
    b.para(
        "After seeing the returns, we checked all 427 pairs and the 208 that met the content and support criteria for a rule to keep or revisit. With 31 in both groups, we had 604 pairs in 38 projects. We registered each of the 214 earlier statements in its own store. All registrations succeeded."
    )
    b.para(
        "The two original flags, resolution and drift, agreed in every case. For 491 pairs an original lookup on the file had returned this note. On each we repeated the issue probe alone, then tried a window of the same width at the farther end of the file. All 491 allowed a nonoverlapping comparison."
    )
    b.grid(
        ["State", "Pairs", "Drift", "File", "Here", "Far", "Read", "Far"],
        [
            [s.title(), *totals([r for r in d if r["state"] == s])]
            for s in ("resolved", "moved", "broken", "ambiguous", "missing")
        ]
        + [["Total", *totals(d)]],
        [122, 55, 55, 50, 50, 50, 52, 48],
        dy=21,
        highlight=(2, 5),
    )
    assert totals(d) == [604, 46, 491, 427, 402, 33, 8]
    b.caption(
        "One registration on each historical checkout.",
        "Drift counts flagged changes. File counts pairs with both probes. Here and Far count explicit lookup in the two windows. The last two columns count automatic delivery in the same order. Three pairs appeared on both reads.",
    )
    b.para(
        "Removing the other records changed no original result, including partial mentions. At the other end of the file, 30 of 427 explicit returns disappeared and five new ones appeared. Automatic delivery lost 30 of 33 and gained five. Whole-file returns stayed the same."
    )
    b.note(
        "The 113 unprobed pairs had no original return on these files. We did not try a different window on them. This selected panel cannot estimate the overall precision of file search."
    )


def returns(b):
    b.page("which-level", LABEL, "What a broken link can still tell us")
    d = checks()
    keep = [r for r in d if r["strict"] == "preserve"]
    change = [r for r in d if r["strict"] == "revise"]
    leads = [r for r in keep if int(r["old_lookup"])]
    assert Counter(r["state"] for r in leads) == dict(broken=28, ambiguous=1)
    assert all(r["old_lookup"] == r["far_lookup"] == "1" and r["path"] == "1" for r in leads)
    assert len({r["id"] for r in leads}) == 26
    assert len({r["earlier"] for r in leads}) == 17
    assert all(not int(r["old_read"]) for r in keep)
    b.lead(
        "Every supported reminder of a choice to keep that appeared at the selected lines also appeared at the other end. Twenty-eight links were broken and one was ambiguous."
    )
    b.para(
        "The 29 pairs represented 17 earlier releases and 26 later assignments. In every case the file name still matched. On the eleven pairs that added a source beyond short search, ten links were broken and one was ambiguous. None of the automatic reads supplied these reasons."
    )
    keys = ("resolved", "moved", "broken", "ambiguous", "missing")

    def group(g):
        return [len(g), *(sum(r["state"] == v for r in g) for v in keys)]

    s = [
        ("Keep", keep),
        ("File", [r for r in keep if int(r["probes"])]),
        ("Here", leads),
        ("Far", [r for r in keep if int(r["far_lookup"])]),
        ("Revisit", change),
        ("File", [r for r in change if int(r["probes"])]),
        ("Here", [r for r in change if int(r["old_lookup"])]),
        ("Far", [r for r in change if int(r["far_lookup"])]),
    ]
    assert [len(g) for _, g in s] == [193, 87, 29, 34, 15, 8, 2, 1]
    assert [r["state"] for r in leads if not int(r["short"])].count("broken") == 10
    b.grid(
        ["Group", "Pairs", "Resolved", "Moved", "Broken", "Ambig.", "Missing"],
        [[key, *group(g)] for key, g in s],
        [92, 50, 80, 65, 65, 65, 65],
        dy=19,
        highlight=(0, 4),
    )
    b.caption(
        "Supporting the old choice can still be risky.",
        "The two reminders of choices to revisit reached two different jobs. The resolved record also arrived automatically. The broken one returned at both ends of its file.",
    )
    b.head("What an explicit query promises")
    b.para(
        "Version 0.1.2 reports a record on its stored file when it cannot place its text there. This preserves a warning even if the text has disappeared or moved away. See endpoints_at in src/traverse.rs, lines 382–395. Where the content resolves at that file, the requested range matters."
    )
    b.para(
        "A return at both ends is consistent with a useful file reminder. It does not show that either passage expresses the earlier rule. Conversely, 55 links still resolved on a file selected for a rule to keep, yet none appeared at the issue lines. Maintaining the address and finding the question are different tasks."
    )
    b.note(
        "This is a check on tool behavior. We did not vary which lines a person chose to read, test whether the distant location was unrelated or ask a worker to trust a warning."
    )
