"""Assignment, exposure and specificity checks for the searchable ticket comparison."""

import csv
import json
from collections import Counter
from statistics import median

from .discussion import source
from .layout import DATA


def inputs(b):
    b.page("mirrors", "Appendix   /   Searchable issues", "What each reader inherited")
    b.lead(
        "All readers knew where to find the discussion. The question was whether linking a handoff or opening the thread automatically would improve the repair."
    )
    plan = [json.loads(r) for r in (DATA / "tickets.jsonl").read_text().splitlines()]
    probes = [json.loads(r) for r in (DATA / "ticket-hooks.jsonl").read_text().splitlines()]
    assert len(plan) == len(probes) == 114
    size = [v["discussion_bytes"] for v in probes]
    assert (min(size), median(size), max(size)) == (144, 1354.5, 32706)
    assert sum(v["clipped"] for v in plan) == 11
    assert sum(v.get("full", False) for v in probes) == 109
    b.para(
        "We returned to all 114 triage jobs with a new checkout. A local commit added the request and a separate file of dated comments. The discussion ranged from 144 to 32,706 bytes, with a median near 1,355. All conditions used the complete request. The earlier triage writer had a shortened request on 11 jobs."
    )
    b.grid(
        ["Condition", "Request file", "Discussion file", "Targeted m3m record"],
        [
            ["Search", "Request only", "Full", "None"],
            ["Linked", "Request only", "Full", "Handoff on issue URL"],
            ["Expanded", "Request + thread", "Full", "None"],
        ],
        [83, 123, 106, 170],
        align="llll",
        dy=23,
        highlight=(1,),
    )
    b.caption(
        "Assignment in M.",
        "We randomized the order of jobs and conditions. Five writers had abstained in J. For them the linked copy is identical to search. We used the very same search answer in each pair.",
    )
    b.head("What was held constant?")
    b.para(
        "Fresh Opus sessions ran in Claude Code at medium effort. Workers could search and read files, inspect Git history, ask m3m for context and edit production Python. We named both paths in every prompt. The request did not ask for a discussion read or a lookup. We excluded later commits, hidden tests and the privileged edit locations used in J. Project execution took place separately."
    )
    b.para(
        "We checked the scheduled commit and source digests. We linked the previous writer’s exact handoff to the URL line. A simulated read of the complete request through the installed client delivered all 109 handoffs in full. Neither control produced one. This gives the placement decision to the operator. It does not guarantee a live return."
    )
    b.para(
        "The primary comparison is linked against search. For a ten-point difference the planned 114 pairs give about 86% power at a paired standard deviation of 0.35 and 65% at 0.45. Sixty-one jobs are from SymPy. Generalization across projects is harder to establish."
    )
    b.head("What data went to a client?")
    assert sum(v["masked_earlier"] for v in plan) == 963
    assert sum(v["masked_discussion"] for v in plan) == 1
    b.para(
        "Before M we found account-specific unsubscribe addresses in quoted public email footers. We masked one occurrence in a current thread and 963 across older archive copies for 75 jobs, keeping byte offsets and original digests. No request or handoff contained a match. The same comment can occur in many histories."
    )
    b.note(
        "Earlier sessions, including triage, used archived public text. Five matches occurred in the earlier local writer inputs. Masking can change token counts. The companion archive omits raw threads and session logs and checks for the detected pattern."
    )


def availability(b):
    b.page(
        "availability", "Appendix   /   Searchable issues", "Would the advice settle the choice?"
    )
    b.lead(
        "Of 24 notes, 22 stated the nominated point. Only 16 specified the action that would satisfy the narrower behavior check. The source discussion contained all 16."
    )
    with (DATA / "available.tsv").open() as stream:
        cases = list(csv.DictReader(stream, delimiter="\t"))
    assert len(cases) == 24
    assert all(x["discussion"] == "D" for x in cases if x["handoff"] == "D")
    b.para(
        "Before collecting M we graded the full request, the discussion and the note separately against each of J’s 24 programs. A clear suggestion counted even if no maintainer had accepted it. We marked alternatives independently. The same assessor already knew the test and J results. This could make a passage look more definite."
    )
    table = []
    for field in ("request", "discussion", "handoff"):
        counts = Counter(c[field] for c in cases)
        rival = sum(c[field] == "D" and field[0] in c["competing"] for c in cases)
        table.append([field.title(), *[counts[v] for v in "DPIN"], rival])
    assert table[2][1] == 16
    b.grid(
        ["Source", "Direct", "Partial", "Incompatible", "None", "Rival too"],
        table,
        [108, 60, 65, 104, 65, 80],
        dy=23,
        highlight=(2,),
    )
    b.caption(
        "Which action?",
        "The first four counts partition the 24 choices in each row. The last counts direct statements with a competing option. Both requests that gave an answer also mentioned an alternative.",
    )
    b.para(
        f"Consider a {source(62, 'SymPy request')} to keep a coefficient. The note explained an internal variable map. It omitted the keyword and setting that changed the public behavior. The discussion required three comments to establish both. In another {source(69, 'case')} the request itself listed support for a self-reference as one option. The note explicitly preferred support."
    )
    b.head("When do we count a return?")
    b.para(
        "A full matching request or discussion counts if it specifies the behavior. So does a complete supporting comment identified in advance, including its URL. For a handoff we require the whole normalized text. We separate the ordinary tool result, automatically appended context and explicit m3m replies. A partial match of 48 characters can show a lead but earns no credit for a complete note."
    )
    b.para(
        "Our cutoff precedes the first attempted edit. A worker making no attempt has until submission. The logs retain up to 6,000 characters per tool return and 8,000 per hook. For the two issue files a silent observer supplied ranges and checksums. We restored a longer read only on a verified match."
    )
    b.para(
        "We count cases with ordinary support in each condition. To that difference we add cases where the linked reader had direct support only through the handoff. The sum is the net change in supported choices before editing. It can be zero even when a note arrived, if the note replaced a discussion read."
    )
    b.note(
        "The receipt test misses reasoning from examples or fragments. A separate reading of ordinary results checks apparent gaps. An explicit suggestion can still be wrong or accompanied by a better objection."
    )
