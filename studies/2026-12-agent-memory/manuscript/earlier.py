"""What a reader might have reconstructed before reaching the relevant comment."""

from statistics import median

from .discussion import source
from .layout import data, rows


def precedents(b):
    b.page(
        "precedent-recovery",
        "Appendix   /   Finding a decision",
        "Could search recover the same rule?",
    )
    b.lead(
        "For 14 of 24 choices a handoff gave an explicit answer we found neither in the request nor in the top results from four other sources. All 14 answers were already in the issue discussion."
    )
    findings = data("precedent-results")
    direct = findings["direct"]["union"]
    assert direct["0011"] == 14 and direct["0010"] == 3 and direct["0000"] == 5
    assert findings["inclusive"]["union"]["either"] == 24
    checklist = rows("precedent-evidence")
    positive = {int(r["number"]) for r in checklist if r["support"] == "D"}
    contrary = {int(r["number"]) for r in checklist if r["support"] == "I"}
    assert positive == {69} and contrary == {18, 64, 72, 94}
    windows = {}
    for r in checklist:
        if r["search"] == "request":
            windows[r["number"]] = windows.get(r["number"], 0) + int(r["windows"])
    assert median(windows.values()) == 42833.5 and findings["unique"] == 368
    b.para(
        "We removed the current thread and the handoff. We queried each collection with the request, then with the intended decision and the program testing it. This second query needs hindsight. Both searches used BM25 over overlapping 1,200-character windows. A typical case had about 43,000 windows across the four collections."
    )
    b.head("Evidence in the top two documents per collection")
    matrix = []
    for group, name in [
        ("checkout", "Opening checkout"),
        ("discussions", "Earlier discussions"),
        ("messages", "Commit messages"),
        ("additions", "Past additions"),
    ]:
        out = [name]
        for code in "DPIN":
            a, c = [
                findings["coverage"][group + "/" + q]["support"].get(code, 0)
                for q in ("request", "informed")
            ]
            out.append(f"{a}   /   {c}")
        matrix.append(out)
    b.grid(
        ["Collection", "Direct", "Partial", "Conflicting", "Neither"],
        matrix,
        [147, 77, 84, 94, 80],
        highlight=(1,),
        dy=23,
    )
    b.caption(
        "Request query  /  informed query.",
        "Each set sums to 24 per row. One analyst judged the best evidence in 368 distinct case and passage pairs before the searchable issue trial. A test, implementation or proposal had to specify the behavior. Analogies count as partial. A conflict favors an incompatible choice.",
    )
    b.para(
        "An earlier discussion contained a working proposal for "
        + source(69, "self-referential strategies")
        + ", already an option in the request. Four checkouts pointed the other way. In "
        + source(94, "attrs")
        + ", for example, both the tests and the manual showed how a dictionary could update a nested object. The later change would instead replace it."
    )
    b.head("How much could the search have missed?")
    for q, total in [("request", 10), ("informed", 15)]:
        r = findings["coverage"]["discussions/" + q]
        assert r["trials"] == 18 and r["found"] == total
    b.para(
        "We separately ranked 18 known supporting comments against the older discussions. Only 10 ranked in the top two using the request. With the answer in the query, 15 did. A reader can also combine clues. Counting even a partial lead, the request or an earlier result offered something in every case."
    )
    b.para(
        "The discussions supplied three further answers the handoffs missed. In "
        + source(62, "SymPy")
        + ", a request to retain a coefficient left the new keyword open. The handoff explained an internal mapping. Three comments together gave the switch and its setting. Five choices remained implicit or unspecified throughout. We cannot infer that information was lost from other sources or that a worker needed the exact words."
    )
    b.note(
        "The analyst knew the expected answers and earlier outcomes. The archived discussions are incomplete. Past additions cover Python and common documentation formats on the first-parent chain. We repeated the searches and preserved locations, scores, judgments and digests."
    )
