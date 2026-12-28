"""The cost of following a suggestion in a replica, then the observed behavior of readers."""

from .layout import data

READS = [
    ("Initial reads only", "whole"),
    ("Repeat the files", "repeat"),
    ("One range per file", "range"),
    ("Two schema ranges", "halves"),
    ("Three schema ranges", "thirds"),
    ("Line by line", "single"),
    ("Two plain lookups", "plain"),
]


def replay(b):
    v = data("read-width-results")
    assert v["stores"] == 192 and v["adapter_differences"] == 0

    def series(role):
        return {k: v["counts"][f"claude-code/{role}/all/{k}"] for _, k in READS}

    named = series("named")
    duty = series("responsible")
    routine = series("routine")
    base = named["whole"]
    assert base["current"] == 7 and named["plain"]["current"] == 153
    assert all(q["current"] == 0 and q["old"] == 96 for q in routine.values())
    assert all(q["targets"] == 160 and q["n"] == 64 for q in named.values())
    b.page("width", "Appendix   /   Display", "The same records, a different read")
    b.lead(
        f"After opening two files, two more reads brought coverage to {named['repeat']['current']} decisions. Two direct lookups brought it to 153 on the same stores."
    )
    b.para(
        "We restored 192 stores in clean checkouts. For each file and client we opened a fresh session, read the whole file and varied the next request. The Claude Code and Codex adapters agreed on every return."
    )
    table = []
    for label, key in READS:
        n = named[key]
        table.append(
            [
                label,
                n["calls"],
                duty[key]["current"],
                n["current"],
                n["complete"],
                f"{n['source_chars'] / 64:,.0f}",
                f"{n['extra_chars'] / 64:,.0f}",
            ]
        )
    b.grid(
        ["Follow-up", "Calls", "Own", "Named", "Full", "Code", "Memory"],
        table,
        [136, 45, 46, 59, 43, 66, 87],
        highlight=(0, 6),
        dy=21,
    )
    b.caption(
        "What each sequence returned.",
        "Own and Named count current targets without conflict out of 160 when assigned the handoff and when also told to use m3m. Full counts named jobs with every target, out of 64. Calls, Code and Memory show extra requests, mean source characters and mean memory characters per named job.",
    )
    b.head("Same source lines, different amounts of advice")
    sizes = v["schema"]["named/all"]
    b.para(
        f"The study build allows 2,000 characters for the display. In {sizes['exceeds']} of 64 named jobs, the distinct reasons available on the schema alone exceeded that length before formatting. Their combined median was {sizes['median']:,.0f} characters. This length check followed inspection of the returns."
    )
    assert len({named[k]["source_chars"] for k in ("range", "halves", "thirds", "single")}) == 1
    b.para(
        "We read six mappings together, in threes, in pairs or singly. Only the last option also split the three exporter lines. Each call has a new allowance."
    )
    b.para(
        f"Initial reads suggested lookup in {base['suggestion']} of 64 named jobs. In {base['only_count']}, a file gave a count without any complete inherited record. The two reads averaged {base['initial_chars'] / 64:,.0f} characters of advice together."
    )
    b.head("Old rules travel too")
    b.para(
        f"Routine stores returned all 96 superseded targets immediately. With responsibility alone the same read surfaced {duty['whole']['old']} and with m3m named it surfaced {base['old']}. Direct lookup also surfaced one obsolete rule in the named group."
    )
    b.note(
        "This replay followed K scoring. It varies both the selection and the space available for a response. It does not estimate a token bill or test a model’s response. Real readers can make different calls, combine paths and receive fragments."
    )
