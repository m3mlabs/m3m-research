"""Two methods of finding older decisions, matched to the same assignment."""

from .layout import data, pct


def scope(b):
    v = data("nomination-counts")
    q = v["pooled"]
    m = v["frame"]
    assert v["combined_support"] == {"code": 345, "request": 71, "discussion": 15}
    assert (m["found"], m["possible"], m["any_projects"]) == (258, 259, 37)
    assert q["unmatched"] == {"eligible": 6, "outside": 7}
    b.page("nomination", "Appendix   /   Relevance", "How often did the first lead miss?")
    b.lead(
        "Asking about one earlier change identified decisions in 30 of 127 requests. Inspecting a second set of leads for the same requests raised the count to 46. Each approach missed cases found by the other."
    )
    b.para(
        "The second review used a calendar of eligible releases. It inspected every earlier change returned by the file index or memory probes. For these 127 requests it found 247 candidate pairs on 67 requests. The other 60 had no return."
    )
    stats = []
    for name, group in [("Cross-file", "lead"), ("Ordinary", "audit"), ("Pooled", "pooled")]:
        r = v[group]
        stats.append(
            [
                name,
                r["jobs"],
                *[
                    r["cells"].get(k, 0)
                    for k in ("same", "different", "single", "calendar", "none")
                ],
            ]
        )
    b.grid(
        ["Request", "Total", "Same", "Other", "One only", "Calendar", "Neither"],
        stats,
        [92, 45, 54, 55, 76, 82, 78],
        dy=22,
        highlight=(2,),
    )
    b.caption(
        "Count each later request once.",
        "Same and Other mean both reviews found a decision, from the same or different earlier releases. One only and Calendar mean just the single nomination or just the calendar found one. The assessor reused ratings of identical pairs.",
    )
    b.head("An earlier change can fall outside the index")
    b.para(
        "Of 13 requests with a decision identified only through the single nomination, seven involved an earlier change outside the calendar. The remaining six qualified but the index and probes missed them. The 16 calendar-only cases show what a single candidate can miss."
    )
    b.para(
        "Across all 952 requests the calendar found a decision on 245. The additional 13 bring the observed count to 258 across 37 projects. Counting an uncertain pair would add one. Only 127 requests received both reviews. The 46 of 127 also overrepresent cross-file leads."
    )
    b.head("What can we infer from a zero?")
    b.para(
        "Among 431 distinct pairs with decisions, the first source of support was the request in 71 cases, the discussion in 15 and the checkout in 345. No pair needed earlier history alone under this rubric. A clue can still require an expert to recognize it."
    )
    s = v["reporting_sensitivity"]
    b.para(
        f"For the single nomination alone, the original 95% interval for a history-only label was 0 to {pct(s['0']['interval'][1], 2)} of the 952 requests. If two of 100 ordinary cases instead earned that label, the interval would extend to {pct(s['2']['interval'][1], 2)}. With five it would reach {pct(s['5']['interval'][1], 2)}."
    )
    b.note(
        "We assume hash order acts like random sampling, invert both hypergeometric tails and add the 27 leads as a census. The sensitivity and overlap analysis followed both reviews. No interval bounds how often a private decision goes missing."
    )
