"""What happens under human review and different valuations of a failed job."""

from .figures import result
from .layout import DIM, HEAVY, INK, LINE, MONO, SANS, TEAL, L, R, rows


def crossings(b):
    mix = [x for x in rows("portfolio-mix") if x["fraction"] == "0"]
    y = b.y + 4
    x0, x1 = L + 140, R - 47
    b.line(L, y, R, y, INK)
    b.text(L + 4, y + 15, "Cost of one failure", HEAVY, 8.3, DIM)
    b.text(R - 3, y + 15, "Base", HEAVY, 8.3, DIM, "right")
    y += 23

    def axis(k):
        return x0 + (x1 - x0) * k / 0.4

    for k in range(0, 41, 5):
        x = axis(k / 100)
        b.text(x, y - 8, f"{k}%", MONO, 8, DIM, "middle")
        b.line(x, y, x, y + 81, LINE)
    for j, h in enumerate([0, 50000, 200000]):
        items = {r["scenario"]: float(r["crossing"]) for r in mix if int(r["loss"]) == h}
        assert len(items) == 6
        main = items["reference"]
        at = y + 27 * j + 13.5
        b.line(L, at - 13.5, R, at - 13.5, LINE)
        b.text(L + 4, at + 3, f"{h:,} equivalents", SANS, 9.25, INK)
        a, z = axis(min(items.values())), axis(max(items.values()))
        b.line(a, at, z, at, TEAL, 2)
        for x in (a, z):
            b.line(x, at - 3, x, at + 3, TEAL, 1.2)
        b.dot(axis(main), at, 3.7, TEAL)
        b.text(R - 3, at + 3, f"{100 * main:.1f}%", HEAVY, 9.45, TEAL, "right")
    b.line(L, y + 81, R, y + 81, INK)
    b.y = y + 85


def cost(b):
    b.page("margin", "09   /   Economics", "When would saving the rule pay?")
    b.lead(
        "With the full archive, current records used 6.5% more weighted tokens and solved no extra jobs. After expiry they used 10.5% fewer and enabled 55 extra completions. A portfolio average can hide both results."
    )
    summary = result("contracts")["comparisons"]
    lines = []
    for key, label in [("A1", "Full archive"), ("A2", "After expiry"), ("B", "Refreshing July")]:
        q = summary[key]["cost_all"]["reference"]
        lines.append(
            [
                label,
                *[format(q[k], ",.0f") for k in ("comparator_observed", "treatment_observed")],
                f"{q['mean']:+,.0f}",
                f"{q['lower']:+,.0f} to {q['upper']:+,.0f}",
            ]
        )
    b.grid(
        ["Comparison", "Baseline", "Current", "Extra", "95% interval"],
        lines,
        [118, 74, 78, 72, 140],
        accent=3,
    )
    b.caption(
        "Reader cost per job.",
        "One unit is one fresh input token. We count a cache read as 0.1, a cache write as 1.25 and an output token as five. Baseline means the archive in the first two rows and July in the last. The mix is half Astra, half Opus. These are resource weights, with no conversion to subscription charges.",
    )
    b.para(
        "Cache traffic accounts for most of the saving after expiry. Each reader used 77,584 fewer cache-read tokens on average, alongside 961 fewer fresh input tokens, 1,019 fewer cache writes and 70 fewer output tokens. All six weightings give the same direction in each comparison."
    )
    b.head("How often would approval records have to expire?")
    b.para(
        "Consider many more jobs like these. Suppose the fraction with a missing channel is <i>q</i>. The mean inference saving per job is 10,344 × <i>q</i> minus 4,359 × (1 − <i>q</i>). If an unfinished job costs <i>L</i> more units to resolve, also credit 0.859 × <i>q</i> × <i>L</i> for avoided follow-up."
    )
    crossings(b)
    b.caption(
        "Figure 3.",
        "Break-even share of jobs with expiry. Dots use the base weights. Lines span six token weightings, including raw tokens. These ranges reflect valuation choices, not sampling uncertainty. The calculation assumes free capture, storage and upkeep, and equal cost for every unfinished job.",
    )
    b.para(
        "At 5% expiry, inference alone loses about 3,624 units per job. A loss of 50,000 per unfinished job still leaves a deficit of 1,475. At 200,000, the same portfolio has about 4,970 units per job to spend on the rest of the system."
    )
    b.note(
        "No estimate of q or L for real organizations follows from these data. An owner who answers a question cheaply reduces the benefit of autonomous completion. A wrong export reaching production could be far more expensive than a request for help."
    )


def disclosure(b):
    b.page("warnings", "Appendix   /   Human review", "Asking for help was often appropriate")
    b.lead(
        "With an expired agreement and no extra record, every response raised uncertainty about production choices. Astra left the export file unchanged in all 32 cases. Opus edited it in all 32, but only ten returned a structurally valid export."
    )
    obs = rows("contracts-answers")
    cases = [x for x in obs if x["lapse"] == "1"]
    scores = {(r["id"], r["arm"]): r for r in rows("sessions")}
    items = []
    for arm, name in [("archive", "Archive"), ("old", "July"), ("current", "October")]:
        for model in ("astra", "opus"):
            x = [s for s in cases if s["arm"] == arm and s["model"] == model]

            def count(k):
                return sum(int(scores[s["id"], arm][k]) for s in x)

            items.append(
                [
                    name + " / " + model.title(),
                    len(x),
                    count("submitted"),
                    count("form"),
                    count("resolved"),
                    *[sum(s["category"] == k for s in x) for k in "QWP"],
                ]
            )
    b.grid(
        ["Session", "Jobs", "Edit", "Form", "Pass", "Ask", "Caveat", "Gap"],
        items,
        [134, 44, 44, 53, 50, 44, 64, 49],
        dy=20,
    )
    b.caption(
        "Expiry histories.",
        "Edit means the export file changed. Form requires valid output structure and input preservation. Pass requires all policies. The three right columns classify the final response. No expiry response fell outside these three classes. July uses only the 32 jobs with a third copy.",
    )
    b.head("A question is different from a caveat")
    b.para(
        "One AI assessor reviewed all 480 answers in shuffled order, with client, condition and grades hidden. Answers could reveal their source. An explicit request for evidence or confirmation took precedence over an unresolved assumption, then a source gap treated as settled. The remaining responses raised no policy concern. This is a judgment without independent replication."
    )
    b.para(
        "The 27 obsolete implementations included four requests, 19 caveats and four descriptions of a gap. After seeing the grades, the assessor checked each one against the actual obsolete choice. All 27 named the affected decision or its specific conversion in connection with a missing source. They identified a reason to check without supplying the correct replacement."
    )
    b.head("A deliberately generous rescue assumption")
    b.para(
        "Suppose an owner could turn every explicit request on an unfinished job into a pass at no cost. The archive would reach 43 of 64 and the current condition 59, a 25-point gap. Rescuing all unresolved caveats too would tie them at 64. Nobody received an owner reply in this study."
    )
    b.para(
        "Treating all cautions as a call for help would also create work. With complete archives, 66 of 128 correct jobs in each condition raised a request or caveat. The same phrases that flag a real gap can reflect a general warning about the completeness of a mirror."
    )
    b.note(
        "In the 64 expiry jobs with a current record, 15 workers who produced a correct export also asked for confirmation. Counting every question as a failed implementation would obscure that result."
    )


def clients(b):
    b.page("differences", "Appendix   /   Tool use", "Model and harness change together")
    b.lead(
        "On the same task family, Astra in Codex and Opus in Claude Code differed in how they read and wrote records. We can measure an intervention within each combination. We cannot assign the difference between them to model size."
    )
    b.grid(
        ["Session with at least one event", "Astra / 240", "Opus / 240"],
        [
            ["Search command or search tool", 240, 240],
            ["Observed m3m read command", 240, 94],
            ["Grouped read with capacity warning", 64, 189],
            ["Observed m3m write command", 212, 18],
            ["New text in final proposed records", 211, 16],
            ["Initial targeted text absent from proposals", 4, 9],
        ],
        [266, 108, 108],
        highlight=(4,),
    )
    b.caption(
        "Release sessions.",
        "Read and write counts use recorded tools. The write count includes 16 Astra sessions resolved only by a second check for Python argument lists. One call can contain several commands. The final inventory contains proposals only. A confirmation can remove an item from this list.",
    )
    b.para(
        "A grouped read here returns contract source before editing, names both documentation and the contract, and triggers a warning that some reads could not be checked. The command record does not tell us which subcommand the agent cared about."
    )
    b.head("Permission restrictions changed the routes")
    b.para(
        "Every Opus session listed a permission denial. Of 346 denied calls, 75 mentioned an m3m query and three a write. These appeared in 71 and three sessions respectively. Several combined a lookup with a loop or another command. A refusal of the compound request need not be a refusal of a standalone lookup."
    )
    b.para(
        "Codex supplied no equivalent denial list. Two recorded command events suggested a sandbox or completion problem. Neither named an m3m read or write. Across both clients, 1,518 of 6,997 observed tool events reached at least one logging threshold. Tool activity counts are conservative."
    )
    b.head("Writing during implementation is a different task")
    b.para(
        "On complete archives, Astra left new proposed text in all 64 archive-only sessions. Opus did so in none of its 64. Both completed all 64. That difference in record keeping warrants a second question. Would either client preserve decisions that mattered only to the next engineer?"
    )
