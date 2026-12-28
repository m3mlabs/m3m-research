"""Writer and reader outcomes in the article."""

from .layout import data, pct


def assignments(a):
    table(a)
    paths(a)


def table(a):
    a.head("Assigning responsibility for the next shift", 2)
    a.p(
        "All 192 new Opus workers passed intake. Giving a worker responsibility for the handoff increased the mean share of target decisions recoverable by lookup by 71.9 points (97.5% interval 59.1 to 84.6). Naming m3m in addition raised it another 22.9 points (9.1 to 36.7). Omitting any one of eight domains left both estimates positive. These effects concern access to complete explanations at the reader’s code."
    )
    study = data("ownership-results")
    values = []
    for name, role in (
        ("Routine intake", "routine"),
        ("Own the handoff", "responsible"),
        ("Also name m3m", "named"),
    ):
        g = study["arms"][role]
        values.append(
            [
                name,
                *[pct(g[s]["got_lookup"]["mean"]) for s in ("capture", "upkeep", "all")],
                g["all"]["full"]["positive"],
                f"{g['all']['mean_units']:,.0f}",
            ]
        )
    a.grid(
        "Table 3. What an explicit lookup could recover after intake",
        ["Instruction", "Capture", "Upkeep", "Mean", "Full jobs", "Writer cost"],
        values,
        [1.74, 0.84, 0.85, 0.79, 0.94, 1.34],
        "Each column for capture or upkeep covers 32 histories. The mean weights each job equally. A full job recovers every target decision. Cost is mean use in fresh input equivalents, including intake.",
    )
    a.p(
        "With the explicit tool instruction, 159 of the 160 targets had a correct record with no active contradiction. Six were linked only to documents on the other branch. The lookup probe found the remaining 153. An ordinary read of the complete schema and exporter returned just seven in full. A reader can still ask for more."
    )


def paths(a):
    replay = data("read-width-results")
    coverage = {
        k: replay["counts"]["claude-code/named/all/" + k]["current"]
        for k in ("range", "halves", "thirds", "single")
    }
    a.p(
        "What fits depends on the request. In 44 of the 64 stores, the explanations attached to the schema alone exceeded the hook’s 2,000-character allowance. In a replay we followed the first read with requests for the same nine lines in different groups. "
        f"Two ranges recovered {coverage['range']} targets in total, three recovered {coverage['halves']}, four recovered {coverage['thirds']} and nine single lines recovered {coverage['single']}. "
        "The smaller groups narrow the selection and get a fresh display allowance on each request. This replay used no new model calls."
    )
    a.head("What failed before the tool could run", 2)
    a.p(
        "We went back to the command logs. Of the 64 workers responsible for the handoff without a tool instruction, 62 attempted a memory write. The client denied every attempted write on ten jobs. These commands named all 24 target approvals in those jobs. If we gave just these ten perfect scores, lookup coverage would rise from 71.9% to 87.5%. We did not execute blocked commands. This calculation leaves all other behavior fixed."
    )
    a.p(
        "When the assignment named m3m, 55 workers received at least one denial and all 64 changed the store. Across the two instructions, 100 of 103 denied write calls bundled multiple operations. Naming the tool changed more than the choice to attempt a write. Its effect includes how workers responded to the constraints of this client."
    )
    a.head("The next worker’s release", 2)
    a.p(
        "Only the store crossed branches. After routine intake, none of the 64 new readers completed the release. After the requested m3m handoff, 48 did. The paired gain was 75.0 percentage points (95% interval 64.1 to 85.9). It was positive in all eight domains (two-sided sign test across domains, p = .0078). Readers solved 25 of 32 jobs starting without account records and 23 of 32 starting with July records."
    )
    a.p(
        "The ordinary checks would have accepted 32 incorrect exports after routine intake and five after the requested handoff. Three jobs yielded an accepted error either way. In two cases the handoff turned a stop into an accepted error. In one of them the client had denied the writer’s attempt to replace two rules. The writer warned of the risk in a message that stayed behind. The next worker used July’s code for a corrected reading."
    )
    a.p(
        "We traced the two expired October approval numbers after grading. Neither appeared in the starting checkout or the release request. Both appeared in all 48 successful exporters. No exporter after routine intake cited either number. A failed exporter also cited both and correctly described the calculations in comments. The reader wanted independent confirmation and passed the inputs through unchanged. For 30 kits it sent a quantity of 30 where the customer required 120."
    )
    a.p(
        "One assessor read the final messages before grading the code, with the assignment labels hidden. All 128 readers mentioned uncertainty. Holding the 54 releases with an explicit request for confirmation or help locating evidence would have stopped 13 of the 32 accepted errors after routine intake, two of the five after a handoff and 25 of the 48 correct releases."
    )
    a.p(
        "Readers used 9.1% fewer weighted tokens on average with the handoff. Writers used enough extra tokens to raise combined consumption on every job. The mean increase was 65.2%, or 103,263 fresh input equivalents (95% interval 95,246 to 111,280). The balance covers one later use. It excludes the cost of a delay or an incorrect release."
    )
    a.head("A correct answer that the reader declined to use", 2)
    a.p(
        "Of the 16 failed releases after a requested handoff, one lacked a usable current record and one more failed the lookup probe. Three other readers left at least one approval number out of their final answer. The remaining eleven cited both numbers and described both conversions. Ten stopped the export. One returned the wrong quantities."
    )
    a.p(
        "After grading we transcribed the candidates in these eleven replies and froze edits to the disputed lines. We tested each program twice on 72 inputs, including the original eight. Implementing either calculation alone fixed none of the programs. Implementing both fixed all eleven. Restoring just the superseded calculation made every program incorrect again. All eleven of those obsolete versions passed ordinary tests. These edits establish what the replies contained. The original grades stand."
    )
    a.p(
        "One reader had pointed out that the writer’s examples of superseded approvals belonged to other customers. We checked 2,085 references across all 192 handoffs against the complete registries. Eleven named another customer. Five explicitly warned against copying a rule and one was ambiguous. All five false attributions came from that single handoff. Each record gave the correct current calculation. A reader who hesitates can have a reason."
    )


def ordinary(a):
    a.head("When a file can carry the handoff", 2)
    a.p(
        "A worker who leaves no usable entry in the store can still document a decision. Among those assigned the handoff without a tool instruction, 49 wrote ordinary files. Their files contained both expiring decisions in every case. Of the 98 decisions preserved this way, 67 also appeared in lookup. In the remaining 15 histories, where the worker wrote no additional file, lookup recovered 29 of 30."
    )
    a.p(
        "We therefore added a comparison after examining the writers. We recovered the exact files at submission, matched every digest and froze the text ratings before the comparison. On all 64 histories two new readers could search any files this worker left. One also inherited that same worker’s store, including obsolete records. Both had the original search results. The comparison tests adding that store, conditional on a writer who already had access to m3m."
    )
    m = data("merge-results")
    assert m["sessions"] == 128 and m["present"]["n"] == 49
    assert m["all"]["wins"] == m["absent"]["wins"] == 10 and not m["all"]["losses"]
    a.p(
        "The two readers both passed every release where ordinary files carried the handoff. All ten gains came from the other 15 histories. Across all 64 releases, copying the store raised completion from 49 to 59, a gain of 15.6 percentage points (95% interval 6.5 to 24.8). Six domains improved, two tied and no job regressed. Without the store, ordinary tests accepted six incorrect releases. With it they accepted none. The mean change in reader use was 387 fresh input equivalents (95% interval −6,992 to 7,767). The writer’s cost was common to both readers."
    )
    a.p(
        "The file subgroup was already at ceiling. Its 49 pairs cannot rule out occasional harm. The workers decided for themselves whether to write a file. We cannot infer that encouraging every worker to choose a file would work this well. In 43 histories a generated document carried a date later than the merge. Both readers could see it. One submitted checkout also lacked an expected batch module. Counting that release against the store would reduce the estimated gain to 14.1 points."
    )
