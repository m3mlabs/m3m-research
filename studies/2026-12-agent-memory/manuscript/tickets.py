"""Change the route to the same discussion with search available in each arm."""

from .layout import ci, data, diff, probability, rows

PAIRS = [
    ("Search to link", "summary_archive"),
    ("Expand to link", "summary_source"),
    ("Search to expand", "source_archive"),
]
ARMS = [("Search", "archive"), ("Linked", "summary"), ("Expanded", "source")]


def table(records, field="observed"):
    rows = []
    for name, key in PAIRS:
        d = records[key][field]
        rows.append(
            [name, d["n"], d["base"], d["treated"], d["wins"], d["losses"], diff(d["net"] / d["n"])]
        )
    return rows


def results(b):
    q = data("ticket-results")
    assert q["physical"] == 337 and q["reused"] == 5 and q["reachable"] == 109
    pairs = q["comparisons"]
    focal = pairs["summary_archive"]
    s = focal["main"]
    assert s["n"] == 114
    b.page("full-ticket", "15   /   Issue discussion", "What if everyone can open the file?")
    b.lead(
        "The packet experiment withheld the discussion from the base reader. We repeated all 114 assignments with the source one file read away. The margin for a note fell from ten repairs to one."
    )
    b.para(
        "We restored each checkout to its state before the pull request opened. A new Opus worker could read the ticket, the separate discussion and earlier conversations, search the code and Git history, and change production Python files. We supplied no edit locations. Only the independent grader could run the project."
    )
    b.para(
        "The search copy started with the issue alone in the request file. The linked copy attached the earlier writer’s note to the issue address using m3m. The expanded copy appended the actual discussion to the request. Every worker knew where to find the separate file."
    )
    b.grid(
        ["Comparison", "Pairs", "From", "To", "Up", "Down", "Net, pp"],
        table(pairs),
        [134, 51, 57, 56, 54, 62, 68],
        dy=23,
        highlight=(0,),
    )
    b.caption(
        "Same job, three routes.",
        "From and To give passing repairs in the order named. Up and Down count repairs gained and lost in the switch. We ran 337 fresh sessions. Five writers abstained, so we used their search sessions in both conditions. The first row is primary.",
    )
    b.head("What the comparison can resolve")
    b.para(
        f"Adding the link changed the pass rate by {diff(s['mean'])} percentage points (95% paired interval {ci(s)}). Before running these readers we specified ten points as a consequential change. The interval for bounded outcomes runs from {diff(focal['bounded'][0])} to {diff(focal['bounded'][1])} points."
    )
    b.para(
        "The paired interval excludes a ten-point average gain here. The wider bound still admits one. The only project with a positive margin was xarray. All seven others tied. One ambiguous evaluation also accounts for the size of the pooled margin."
    )
    b.para(
        f"Live sessions received {q['arms']['summary']['pre_handoff']} of 109 handoffs in full before editing or stopping. The search readers received the full discussion by that boundary on {q['arms']['archive']['pre_thread']} of 114 jobs. This is a test of adding a summary when the location of the source is known."
    )
    b.note(
        "The earlier packet experiment and this checkout comparison share jobs, notes and tests. The tools, available code, localization help and draws differ. Subtracting one effect from the other does not isolate the effect of opening a discussion."
    )


def pathway(b):
    evidence = data("available-results")
    p = evidence["matched"]
    a = evidence["revised_matched"]
    u = a["only"]
    b.page("rule-gap", "15   /   Issue discussion", "Did the note supply something new?")
    b.lead(
        "A note can reach a worker who already has the information. It can also replace a search the worker would otherwise have made. We followed 24 specific behaviors from the discussion through to the tests."
    )
    b.para(
        "Before these sessions an assessor checked whether the request, discussion and note individually specified the behavior. Two requests qualified, as did 19 discussions and 16 notes. A proposal counted even if someone else disagreed. We then checked for a complete return of each qualifying source or the cited supporting comment."
    )
    values = []
    for title, key in ARMS:
        counted = evidence[key]["timing"]
        states = evidence[key]["all"]
        values.append(
            [
                title,
                counted["n"],
                counted["ordinary"],
                counted["handoff"],
                counted["only"],
                counted["combined"],
                states["choice"],
                states["resolved"],
            ]
        )
    b.grid(
        ["Reader", "Timed", "Source", "Note", "Alone", "Either", "Rule", "Job"],
        values,
        [96, 55, 62, 47, 60, 57, 54, 51],
        dy=22,
        highlight=(1,),
    )
    b.caption(
        "Evidence by the first attempted edit or submission.",
        "Source and Note count directly supporting returns. Alone counts a note with no counted source. Either counts each session once. Rule is the isolated check passing twice. Job is the full repair. These two outcomes use all 24 jobs in each arm, including any with uncertain timing.",
    )
    b.head("Addition or substitution?")
    assert not u["n"] and not p["added"] and not p["ordinary_change"]
    assert p["linked"]["combined"] == p["search"]["combined"] == 19
    both, neither = (evidence["summary"]["paths"][k] for k in ("1/1", "0/0"))
    b.para(
        f"All {both['n']} supporting notes arrived alongside an ordinary source that supplied the same choice. In this group {both['choice']} linked readers passed the isolated test and {both['resolved']} passed the job. We observed no case where only the note supplied the missing behavior. Ordinary evidence reached the same 19 pairs in both policies."
    )
    b.para(
        f"On the other {neither['n']} jobs, we masked the policy and grades and read both workers’ ordinary tool returns. All ten sessions contained clues. None supplied another direct statement. Even so, {neither['choice']} linked readers passed the isolated test. In one case a suggestion to undo an earlier change and a separate diff together implied the intended behavior."
    )
    b.para(
        "Across all 24 jobs, switching from search to linked lost one isolated pass and gained none. On the full repair it lost two and gained none. One linked reader made no edit. With no cases of exclusive support, this panel cannot estimate how often the note alone would rescue a decision."
    )
    b.note(
        "These groups depend on which tools the workers chose. A worker could also infer the rule, read a useful fragment, or know it from training. The paired comparison of assigned policies is the test of impact."
    )


def robustness(b):
    q = data("ticket-results")
    p = q["comparisons"]["summary_archive"]
    h = p["project_signs"]
    s = p["main"]
    b.page("ticket-detail", "Appendix   /   Searchable issues", "Did the same repairs change?")
    b.lead(
        "We kept every assignment from the issue study, including the ones with no concrete implementation proposal. Here each job supplies one linked and one search verdict."
    )
    b.para(
        f"Of the {h['groups']} projects, {h['positive']} favored the link, {h['negative']} favored search and {h['tied']} tied. Giving each project equal weight gave {diff(h['equal_weight'])} points. Removing each project in turn gave {diff(h['drop_min'])} to {diff(h['drop_max'])} points. The two-sided tail probability was {probability(s['sign_flip'])} across discordant jobs and {probability(h['grouped_tail'])} under project sign flips."
    )
    groups = []
    for title, key in [
        ("Proposal in thread", "proposal"),
        ("No proposal", "no_proposal"),
        ("Choice test", "choice"),
        ("No choice test", "other"),
        ("Longer discussion", "long"),
        ("Shorter discussion", "short"),
        ("Full author request", "complete_request"),
        ("Clipped request", "clipped"),
    ]:
        x = p["strata"][key]
        groups.append([title, x["n"], x["base"], x["treated"], x["wins"], x["losses"]])
    b.grid(
        ["Jobs", "Pairs", "Search", "Linked", "Up", "Down"],
        groups,
        [159, 61, 72, 69, 56, 65],
        dy=18.6,
        highlight=(0, 1),
    )
    b.caption(
        "Descriptive splits.",
        "These are four partitions of the same 114 jobs. A longer discussion exceeds 460 tokens. Clipped refers to the earlier writer’s view of the request. All checkout readers could see the whole request.",
    )
    b.head("The previous verdicts")
    x = p["earlier_current"]
    out = []
    for name, key in [("Note better", 1), ("Tie", 0), ("Note worse", -1)]:
        vals = [x.get(f"{key}/{cur}", 0) for cur in (1, 0, -1)]
        out.append([name, *vals, sum(vals)])
    assert [r[-1] for r in out] == [14, 96, 4]
    b.grid(
        ["Packet", "Link better", "Tie", "Link worse", "Total"],
        out,
        [129, 104, 71, 101, 77],
        dy=19,
        highlight=(1,),
    )
    b.caption(
        "Each task appears in one cell.",
        "Rows give the earlier packet result for the note versus the base. Columns give linked versus search in the checkout. These are different draws on related inputs.",
    )
    v = p["strict"]
    b.para(
        f"Requiring both test runs to pass gave {v['wins']} gains and {v['losses']} losses. Allowing either grade in every technically uncertain arm gave {diff(p['uncertain']['lower'])} to {diff(p['uncertain']['upper'])} points. There were {p['edit_identical']} pairs with the same nonempty edit."
    )


def tools(b):
    q = data("ticket-results")
    arms = q["arms"]
    x = arms["summary"]
    b.page("issue-tools", "Appendix   /   Searchable issues", "Search, reading and explicit recall")
    b.lead(
        "We separated ordinary results from the extra context m3m supplied on the same tool call. A lookup that returned the full note also qualified, even if the worker did no text search."
    )
    values = []
    for title, key in [
        ("Full request", "whole_issue"),
        ("Separate discussion file", "separate"),
        ("Any discussion text", "discussion"),
        ("Complete discussion", "thread"),
        ("Nominated comment", "target"),
        ("Specific proposal", "proposal"),
        ("Full note", "handoff"),
        ("Automatic on search", "search_hook"),
        ("Automatic on other tool", "read_hook"),
        ("Explicit request succeeded", "manual"),
    ]:
        values.append(
            [title, *[f"{arms[k]['pre_' + key]} / {arms[k]['saw_' + key]}" for _, k in ARMS]]
        )
    b.grid(
        ["Return", "Search", "Linked", "Expanded"],
        values,
        [177, 94, 101, 110],
        dy=19.3,
        highlight=(2, 3, 6),
    )
    b.caption(
        "Early / ever, out of 114 per policy.",
        "Early means before the first attempted production edit, or up to submission in a session without one. Any discussion text requires a complete comment or a qualifying partial match. Separate file counts access even to a portion. The nominated comment and proposal were chosen in the earlier review. A full note requires the complete normalized text.",
    )
    b.head("What the worker asked for")
    b.para(
        f"The linked sessions included {x['ask_lookup']} explicit lookup attempts, {x['ask_show']} show attempts and {x['ask_status']} status attempts. The note came through both automatic and explicit channels in {x['mixed']} sessions. Startup returned a complete note in {x['saw_start']}. Among workers who tried to edit, {x['editor_both']} received both a full note and some discussion before the attempt."
    )
    values = []
    for title, key in ARMS:
        g = arms[key]
        values.append(
            [
                title,
                g["calls"],
                g["sessions_with_denial"],
                g["clipped_sessions"],
                114 - g["timing"],
                g["no_attempt"],
                g["verified"],
                g["meter"],
            ]
        )
    b.grid(
        ["Policy", "Calls", "Blocked", "Clip", "Time?", "No edit", "Exact", "Total"],
        values,
        [91, 56, 60, 45, 57, 61, 56, 56],
        dy=19,
    )
    b.caption(
        "Session and logging checks.",
        "Blocked and Clip count jobs with a denied call or a clipped log entry. Time? flags uncertain event order. No edit means no attempt. Exact counts ticket ranges recovered by digest among reads with a meter entry. Calls and meter entries count events. Five linked rows reuse search.",
    )
    b.note(
        "The logger retains at most 6,000 characters per result and 8,000 per hook. We checked the ranges of both ticket files against a separate checksum log. Clipping here describes the instrument. A reader could have seen more."
    )


def amount(x):
    return f"{x:+,.0f}" if abs(x) >= 0.5 else "0"


def resources(b):
    pairs = data("ticket-results")["comparisons"]
    compared = [pairs[k]["cost"] for _, k in PAIRS]
    main = compared[0]
    b.page("ticket-units", "Appendix   /   Searchable issues", "Counting the cost of one handoff")
    b.lead(
        "The linked policy uses a separate writer. We charged its original Opus call once on every assignment, including the five where it returned no note."
    )
    values = []
    for label, key in [
        ("Input", "input"),
        ("Cache read", "read"),
        ("Cache write", "write"),
        ("Generated", "output"),
        ("Total", "raw"),
        ("Seconds", "seconds"),
    ]:
        r = main[key]
        values.append(
            [
                label,
                *[
                    f"{v:,.0f}"
                    for v in (r["baseline"], r["treated"], compared[2][key]["treated"], r["author"])
                ],
            ]
        )
    b.grid(
        ["Mean per job", "Search", "Linked", "Expanded", "Writer"],
        values,
        [129, 88, 88, 93, 84],
        highlight=(4,),
        dy=20,
    )
    b.caption(
        "Client counters.",
        "The first three columns are readers. The last covers only writing. Reused readers count at their observed usage in each policy. Durations include client and tool overhead. We never used them in a score or token price.",
    )
    b.head("How much did usage change?")
    values = []
    for title, key in [
        ("Reference", "reference"),
        ("Lower read weight", "fast_cache"),
        ("No cache discount", "flat_cache"),
        ("Equal weights", "raw"),
        ("Lower output", "low_output"),
        ("Higher output", "high_output"),
    ]:
        t, s, a = [r[key] for r in compared]
        values.append(
            [
                title,
                amount(t["reading"]["mean"]),
                amount(t["all_in"]["mean"]),
                amount(s["reading"]["mean"]),
                amount(s["all_in"]["mean"]),
                amount(a["reading"]["mean"]),
            ]
        )
    b.grid(
        ["Weights", "L–S", "Plus W", "L–E", "Plus W", "E–S"],
        values,
        [135, 69, 70, 69, 70, 69],
        highlight=(0,),
        dy=19,
    )
    b.caption(
        "Change in input-equivalent units.",
        "L, S and E denote linked, search and expanded. Each Plus W column adds the writer to the preceding contrast. Positive means more use. Reference weights for input, cache read, cache write and generation are 1, 0.1, 1.25 and 5. The alternatives reduce the read weight to 0.05, set both cache weights to 1, equalize all four weights, or change the output weight to two or ten.",
    )
    r = main["reference"]
    s = r["all_in"]
    v = r["reading"]
    b.para(
        f"Under reference weights, linked readers used {-v['mean']:,.0f} fewer units per job than search ({-v['mean'] / r['baseline']:.1%}, paired 95% limits {-v['upper']:,.0f} to {-v['lower']:,.0f} fewer). Writing added {r['author']:,.0f} units, absorbing most of that difference."
    )
    b.para(
        f"The reference change including writing was {amount(s['mean'])} units per job. The descriptive 95% paired interval runs from {amount(s['lower'])} to {amount(s['upper'])}. The median paired difference was {amount(r['one_median'])}."
    )
    b.note(
        "The costs omit storage, attachment, service operations, later verification and engineering time. They describe the measured responses and cache behavior. No subscription bill or financial return follows from them."
    )


def requests(b):
    b.page(
        "issue-request-groups", "Appendix   /   Searchable issues", "Did the note replace a search?"
    )
    b.lead(
        "Every reader requested the discussion, even with the whole thread appended to the ticket. Requests to look up memory separately fell sharply."
    )
    d = data("ticket-requests")
    groups = [d[k + "_linked_frame"] for _, k in ARMS]
    assert all(t["n"] == 109 for t in groups)
    assert sum(d[k]["total"]["same"] for _, k in ARMS) == 337
    b.para(
        "We matched 4,346 tool requests to client results by identifier. The 109 issues with a writer’s note each have three fresh sessions. All three had the m3m instructions and tools. Only the linked session had an actual ticket record."
    )
    values = []
    for title, key, name in [
        ("Asked for lookup", "sessions", "lookup"),
        ("Lookup returned without error", "sessions", "ok_lookup"),
        ("Lookup requests", "total", "lookup"),
        ("Denied lookups", "total", "deny_lookup"),
        ("All denials", "total", "denied"),
        ("File reads", "total", "Read"),
        ("Text searches", "total", "Grep"),
        ("File pattern searches", "total", "Glob"),
        ("All tool requests", "total", "calls"),
        ("Response groups", "total", "groups"),
        ("Groups asking only for lookup", "total", "only_lookup"),
    ]:
        values.append([title, *[f"{z[key][name]:,}" for z in groups]])
    b.grid(
        ["109 issues per policy", "Search", "Linked", "Expanded"],
        values,
        [220, 83, 80, 99],
        dy=18.0,
        highlight=(0, 1, 8),
    )
    b.caption(
        "The first two rows count sessions.",
        "We counted commands beginning with m3m lookup. All four linked sessions that requested a lookup had a search counterpart that did so. Most denials were shell requests concerning the worklog. Ordinary file tools remained available.",
    )
    b.head("The event clock can mislead")
    b.para(
        "In 94 of the 109 linked sessions the client logged the discussion request after the ticket result. Yet all 337 pairs of file requests shared fresh input, cache read and cache creation counters. Grouping successive responses with identical counters recovered each session’s three reported totals exactly."
    )
    b.para(
        "The two reads could have been chosen together. A hook can interrupt a stream. The log has no trusted boundary between decisions. The drop in explicit lookups is observable, while a choice to verify the note by reading the source remains unproven."
    )
    b.note(
        "Groups requesting only lookup carried 286,254 weighted input units under search and 16,882 under linked. These include earlier context. We cannot assign savings to a particular call. A baseline without m3m installed would incur no such requests."
    )


def disagreements(b):
    b.page(
        "issue-inspection",
        "Appendix   /   Searchable issues",
        "What separated the thirteen repairs?",
    )
    b.lead(
        "Each losing attempt had received the discussion. Every linked worker in these pairs also had the note. We returned to the earlier nominations, read both edits and traced the first failed checks."
    )
    issues = rows("ticket-splits")
    labels = data("ticket-explanations")["labels"]
    assert len(issues) == sum(labels.values()) == 13
    values = []
    for title, kind in [
        ("Test separates positions on the point", "Different"),
        ("Same choice on that point", "Shared"),
        ("Failure concerns a different point", "Separate"),
        ("Unclear which point failed", "Open"),
        ("No technical nomination", "None"),
    ]:
        values.append([title, *[labels.get(k + "/" + kind, 0) for k in ("summary", "archive")]])
    b.grid(
        ["Interpretation", "Linked wins", "Search wins"],
        values,
        [287, 96, 99],
        dy=20.5,
        highlight=(0, 1),
    )
    b.caption(
        "A single assessor saw the results.",
        "A fresh trace matched the overall grade on every losing edit. Twelve matched both previous runs in detail. One Hypothesis edit produced four, five and four failing checks across the three runs.",
    )
    b.head("The closest match to advice")
    b.para(
        "For Hypothesis issue 3328 the comment suggested counting executed examples and skipping a test in the plugin when the count was zero. The linked repair tracked execution with a flag. Search looked at enabled phases. A phase can be enabled yet have nothing to replay. Only the flag handled an empty database. Both solutions put the check in the core. Both workers received the proposal."
    )
    b.head("Following a decision can still fail")
    b.para(
        "For issue 2966 both workers kept the test marker and attached the requested handle. Both passed our choice probe. On the linked side the getter returned a wrapper. The hidden test expected an error as soon as a property was read. That difference was absent from the decision."
    )
    b.para(
        "For SymPy issue 21659 the note recorded a volunteer and repeated the request for clearer errors. The linked worker raised a helpful exception. The integrated test expected the function to accept the transposed inputs. Search did. A hidden requirement can make a reasonable response look wrong."
    )
    b.note(
        "The archive pairs each explanation with a competing account, edit size, affected checks and outcomes in the expanded and earlier packet conditions. Neither a matching edit nor a later explanation establishes which sentence caused a choice."
    )
