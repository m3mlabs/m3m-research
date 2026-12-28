"""The same dated discussions, this time available to everyone."""

from .layout import ci, data, diff


def tickets(a):
    d = data("ticket-results")
    q = d["comparisons"]["summary_archive"]
    usage = data("ticket-requests")
    assert usage["asked_search_linked"] == {"0/0": 26, "1/0": 79, "1/1": 4}
    assert [q["earlier_current"][k] for k in ("1/1", "1/0", "1/-1")] == [1, 12, 1]
    a.head("When everyone can open the discussion", 2)
    a.p(
        "What happens if we put the source one read away? On the same 114 jobs we gave Opus the full checkout and told it where to find the request and separate discussion. We supplied no edit windows. All three policies included m3m. One added a link to the earlier writer’s note. Another appended the discussion itself to the request."
    )
    labels = [
        ("Search to link", "summary_archive"),
        ("Search to expansion", "source_archive"),
        ("Expansion to link", "summary_source"),
    ]
    table = []
    for name, key in labels:
        r = d["comparisons"][key]
        v, s = r["observed"], r["main"]
        table.append(
            [name, v["base"], v["treated"], v["wins"], v["losses"], diff(s["mean"]), ci(s)]
        )
    a.grid(
        "Table 7. The same 114 issues with a searchable discussion",
        ["Change", "From", "To", "Gains", "Losses", "Points", "95% interval"],
        table,
        [1.78, 0.54, 0.41, 0.57, 0.62, 0.61, 1.97],
        "From and To count passing repairs. The first row was primary. We ran 337 sessions. On five abstentions the linked policy used the search session. The other rows give descriptive comparisons.",
    )
    a.p(
        "The paired interval excludes a ten-point average gain on this panel. A more conservative interval extends from −9.7 to +11.7 points. Seven of eight projects tied. Of the 14 earlier gains with a note, one recurred, twelve became ties and one reversed. The two studies share tasks. They differ in many ways besides the availability of a discussion."
    )
    a.p(
        "The whole discussion reached every worker before an edit attempt or submission. All 109 handoffs reached the reader through a hook on the request. Of the 24 choices, 16 had direct support from a note. Each also had direct support from an ordinary return. Search alone supplied direct evidence for 19, the same 19 as the two other policies. The five remaining pairs all contained partial clues. The linked workers passed 21 isolated checks against 22 with search."
    )
    a.p(
        "Reading the log in time order would invite a stronger claim. In 94 of 109 linked sessions the discussion request appears after the ticket result. Yet both requests shared the same three input counters in all 337 sessions. They could have been chosen together. We cannot infer a deliberate check of a summary against its source."
    )
    a.p(
        "Explicit lookup requests did change. On the 109 jobs with notes, 83 search workers made one or more such requests, against four linked workers and 95 with expansion. Linked readers used 7.9% fewer weighted tokens than search readers across the 114 jobs. Charging one writer left a mean change of −985 units, with a paired 95% interval of −6,624 to +4,653. We did not measure a client without the memory tools."
    )
    a.p(
        "We inspected all thirteen changes in verdict. In seven, the workers made the same choice on the nominated point. In one, both kept a test marker and added the requested handle.",
        (
            "Hypothesis, maintainer preference for adding the handle, issue 2966, May 18, 2021.",
            "issue 2966",
            "https://github.com/HypothesisWorks/hypothesis/issues/2966#issuecomment-843635801",
        ),
        " Both passed the choice probe. The linked edit deferred raising an error until after a property was read. The later test expected it immediately. In a separate case, the search suite stopped at a CPU guard. Both repairs passed that case’s targeted test twice in isolation. Counting the stopped suite as successful would leave the primary comparison tied.",
    )
