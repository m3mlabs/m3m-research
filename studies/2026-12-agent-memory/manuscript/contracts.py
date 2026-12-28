"""Main text on synthetic matched trials and receipt-level mechanisms."""

from .figures import forest, moves, point, result
from .layout import WARM, data, rows


def outcome(b):
    b.page("outcome", "05   /   Controlled results", "The result turns on what survives")
    b.lead(
        "When the approvals survived in the archive, agents found enough to solve every job. When the archive lost two rules, a current handoff enabled 55 of 64 jobs to finish correctly. Without it, none did."
    )
    q = [("All six, full archive", "A1"), ("Two expired rules", "A2"), ("Three revised rules", "B")]
    assert [point(k)["gained"] for _, k in q] == [0, 55, 26]
    b.para(
        "We completed all 480 sessions on 192 histories. Each client ran 240. Every assigned session finished on its original configuration. We graded the resulting Python on hidden inputs. Each rule earned credit only for the right behavior across the probes. A job required all six, the right interface and an unchanged input."
    )
    forest(b, q, step=20, shade=(-10, 10), dy=31, header="Rule accuracy")
    b.caption(
        "Figure 1.",
        "Mean paired difference in percentage points with 98.33% intervals. The first two rows add current summaries to the archive. The third refreshes July summaries to October. Shading marks the ten-point scale set in advance for the first comparison. Histories recur in the third row.",
    )
    b.head("Search had enough information")
    b.para(
        "With complete records, both arms implemented all 768 choices. Only 216 approvals appeared in the initial search results. All 552 other choices also came out right. The first interval fits within the prespecified band. There was no room to improve correctness here, even though finding the evidence took work."
    )
    b.head("A missing dependency blocked the rest of the job")
    b.para(
        "After expiry, current summaries raised correctness from 0 to 110 of 128 unavailable choices. The two choices moved together within every job. The same intervention also raised correct behavior on the <i>four retained rules</i> from 40 to 248 of 256. Without a complete contract, many agents left the export unimplemented or made it stop with an error."
    )
    b.para(
        "That spillover matters. Of the 208 gains on retained rules, 205 had an observed approval in both copies before editing or stopping. Counting those gains as separate facts supplied by memory would misstate the mechanism. The large effect measures preservation of otherwise missing approvals together with the route used to deliver them."
    )
    b.note(
        "All eight domains showed a gain under expiry. Omitting any one gave 83.9 to 89.3 points. An additional 64 input records per history changed none of the 2,880 rule scores or 480 job scores. Fresh runs on a different population of problems could differ."
    )


def evidence(b):
    b.page("pathway", "06   /   Mechanism", "Where did the evidence come from?")
    b.lead(
        "Granite’s carton rule had expired. Astra searched the archive and asked for the approvals. With the linked summaries, its third tool call both read the field map and searched for Granite. The hook returned the October multiplier of twelve."
    )
    doc = data("pathways")
    assert doc["A2"]["t"]["early"] == 112 and doc["A1"]["t"]["shared"] == 526
    b.para(
        "Call four requested the map explicitly, but the log is clipped. On call nine, m3m status returned the rule again. Astra first attempted the edit on call eleven. Its program used twelve and passed. That sequence suggests a mechanism. The randomized comparison supplies the evidence about outcomes."
    )
    b.grid(
        ["Current approval seen through", "Full archive", "After expiry"],
        [
            ["Ordinary evidence alone", 204, 0],
            ["Both ordinary evidence and m3m", 526, 0],
            ["m3m alone", 32, 112],
            ["Neither observed", 6, 16],
            ["Total eligible choices", 768, 128],
        ],
        [260, 111, 111],
        highlight=(2,),
        dy=20,
    )
    b.caption(
        "Table 2.",
        "Both columns include the current handoff. The first counts all six choices in full archives. The second counts only the two expired choices. Ordinary evidence includes the ticket and tool returns from files or searches. A receipt requires the approval identifier and operational text together.",
    )
    b.head("Search and memory often arrived together")
    b.para(
        "All sessions used search. Of 558 full-archive choices with a memory receipt, 526 also had ordinary evidence. Across the 128 jobs we saw 809 search calls with current records and 713 without. Search includes file discovery and shell calls that also read files. A hook can fire on one of those reads even when the search itself misses."
    )
    b.para(
        "Both expired choices arrived together on 56 jobs. In 30, the first receipt came through a hook on a call that both searched and read the contract. In 13, another hook delivered it. In eight, an explicit lookup supplied it. Five received both the mixed hook and the lookup in one call. All 110 field gains followed delivery. Two delivered choices still went unused."
    )
    b.head("Could a stronger search recover the same rules?")
    b.para(
        "For each of the 64 histories we generated four possible pairs of expired decisions. Every pair gave the archive reader exactly the same files, Git history, task, search results and background memories. A fixed guess could satisfy both choices in at most one of the four cases. The actual archive submissions satisfied neither expired choice under any pairing."
    )
    b.note(
        "We count returns strictly before the first attempted export edit, or through session end for an unchanged export. At least one event per session reached a logging limit. Missing receipts can reflect clipping. A returned passage establishes availability only."
    )


def maintenance(b):
    b.page("upkeep", "07   /   Upkeep", "Five right choices can hide a failure")
    b.lead(
        "With an expired agreement and a July handoff, 27 of 32 agents produced an export with exactly five correct fields. Each sixth field implemented the superseded rule. None of those 32 jobs passed in full."
    )
    triple = [x for x in rows("contracts-effects") if x["question"] == "gap_current_old"]
    assert (
        len(triple) == 32
        and len([x for x in rows("contracts-answers") if x["obsolete"] == "1"]) == 27
    )
    b.head("Venture’s label changed in October")
    b.para(
        "July required a label starting with LP- and at least six digits. October required PK and at least eight. Coverage codes stayed the same. Both decisions disappeared from Venture’s archive. In separate copies, Opus had access to the archive, the old record or the revised one."
    )
    b.grid(
        ["r040, input ID 42", "Tracking label", "Coverage", "All fields", "Release"],
        [
            ["Archive", "No export", "No export", "0 / 6", "Stops"],
            ["With July", ("LP-000042", WARM), "Correct", "5 / 6", ("Wrong ID", WARM)],
            ["With October", "PK00000042", "Correct", "6 / 6", "Complete"],
        ],
        [118, 110, 90, 77, 87],
        align="lllrl",
        highlight=(2,),
    )
    b.caption(
        "Illustrative input.",
        "The table applies the observed rules to ID 42. In both handoff copies the second tool call returned the rules. Both programs followed the surviving October approvals for the other four choices. The same method that rescued coverage made the stale label plausible.",
    )
    b.head("What a refresh changed")
    b.para(
        "Across the 96 three-way histories, refreshing increased accuracy on the three revised choices from 250 to 278 of 288, a gain of 9.7 points. Job completion rose from 64 to 90 of 96. All of the net gain came from the 32 histories with expiry. In the other 64, every copy passed, including 51 July sessions that received the older rules."
    )
    moves(
        b,
        [
            ("Revised choices", "B"),
            ("Full archive", result("contracts")["comparisons"]["full_current_old"]["primary"]),
            ("With expiry", result("contracts")["comparisons"]["gap_current_old"]["primary"]),
        ],
    )
    b.caption(
        "Figure 2.",
        "Paired histories by the direction of change on revised choices. In one history the current copy withheld the entire export and lost two otherwise recoverable choices. The mean gain after expiry was 29.2 points, with a descriptive 95% interval of 19.2 to 39.2.",
    )
    b.para(
        "All 27 workers who used an obsolete rule mentioned the missing source for that field. Only four explicitly asked for confirmation. A reviewer reading the answer could catch a problem that a system shipping the code automatically would inherit."
    )
    b.note(
        "The refresh comparison held the six linked locations fixed and supplied updated text for every approval. It tests the return to successful maintenance. The effort and likelihood of a worker doing this are separate questions."
    )
