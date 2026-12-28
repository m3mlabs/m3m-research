"""What the same Opus writers proposed, committed and left accessible across branches."""

from .layout import DIM, HEAVY, INK, LIGHT, MONO, SANS, TEAL, L, R, ci, data, diff, pct, rows

ROLES = [("Routine", "routine"), ("Own handoff", "responsible"), ("Name m3m", "named")]


def capture(b):
    a = data("ownership-results")
    assert a["sessions"] == 192 and a["histories"] == 64
    b.page("capture-assigned", "12   /   Responsibility", "Who leaves a usable handoff?")
    b.lead(
        "All 192 workers passed intake. On the same 64 jobs, the number that left every target decision accessible by lookup rose from zero to 45 when assigned the handoff, then to 60 when asked to use m3m."
    )
    groups = []
    for name, role in ROLES:
        q = a["arms"][role]
        assert q["all"]["pass_intake"]["positive"] == 64
        groups.append(
            [
                name,
                pct(q["capture"]["got_lookup"]["mean"]),
                pct(q["upkeep"]["got_lookup"]["mean"]),
                pct(q["all"]["got_lookup"]["mean"]),
                f"{q['all']['full']['positive']} / 64",
                f"{q['all']['mean_units']:,.0f}",
            ]
        )
    b.grid(
        ["Instruction", "Capture", "Upkeep", "Average", "Full jobs", "Cost per job"],
        groups,
        [109, 66, 63, 73, 78, 93],
        highlight=(2,),
        dy=24,
    )
    b.caption(
        "What counts.",
        "The lookup must return the entire current rule at the schema or exporter with no live contradiction. We divide by the two or three target decisions in that job, then average the 64 fractions. Cost is mean writer use in fresh input equivalents.",
    )
    b.head("The effect of each instruction")
    effects = []
    for title, role in [("Add responsibility", "responsible"), ("Also name m3m", "named")]:
        r = a["contrasts"][role]["got_lookup"]
        lo, hi = min(r["leave_out"].values()), max(r["leave_out"].values())
        assert r["alpha"] == 0.025 and r["sign_flip"] < 0.001
        effects.append(
            [
                title,
                f"+{100 * r['mean']:.1f}",
                ci(r),
                f"{r['gained']} / {r['lost']}",
                f"{lo * 100:.1f} to {hi * 100:.1f}",
            ]
        )
    b.grid(
        ["Change", "Points", "97.5% interval", "Up / down", "Omit one domain"],
        effects,
        [118, 55, 104, 83, 122],
        dy=21,
    )
    b.caption(
        "Paired changes.",
        "Each comparison uses all histories. Up and down count jobs with a larger or smaller fraction recovered. Both exact sign randomization probabilities were below 0.001. Omission ranges give the eight estimates after dropping one domain at a time.",
    )
    b.para(
        "Naming m3m moved lookup coverage most on first capture. The writer often chose a plain file when free to choose. File content can be valuable on a shared branch, and we test that situation separately."
    )
    b.para(
        "One of 64 routine workers wrote about maintaining the validator’s input types. No routine worker left a recoverable target decision. All 96 superseded choices stayed active. The workers had received all six sign-offs and had been told that a different team owned the exporter."
    )
    b.head("What changed when we named the tool?")
    b.para(
        "Already 62 of 64 workers with handoff responsibility proposed a memory write. Claude Code denied every such call for ten of them. With m3m named, 64 proposed writes and all changed the store. The effect includes persistence after a refusal. It also includes extra work, averaging 18,194 more input equivalents per job than responsibility alone."
    )
    b.note(
        "These numbers describe what a scripted probe could retrieve. Two other events matter for release. A worker has to receive the relevant rule in time and then apply it correctly."
    )


def comparison(b, items, n, title):
    b.space(5)
    b.text(L, b.y + 8, title, HEAVY, 8.5, DIM, track=0.55)
    b.space(16)
    for label, v in items:
        b.text(L, b.y + 9, label, SANS, 9.4, INK, limit=148)
        b.rect(L + 153, b.y + 1, 259, 9, LIGHT)
        b.rect(L + 153, b.y + 1, 259 * v / n, 9, TEAL)
        b.text(R, b.y + 9, f"{v} / {n}", MONO, 9.4, TEAL, "right")
        b.space(18)
    b.space(3)


def records(b):
    b.page("claims", "Appendix   /   Capture", "A good statement can be out of reach")
    b.lead(
        "When given a tool instruction, workers preserved 159 of 160 target decisions. Six were attached only to files that stayed behind. A seventh still carried the old rule."
    )
    details = rows("ownership-fields")
    values = []
    for name, role in ROLES:
        for group in ["capture", "upkeep"]:
            g = [
                r
                for r in details
                if r["arm"] == role and r["target"] == "1" and r["start"] == group
            ]
            values.append(
                [
                    name,
                    group,
                    len(g),
                    *[
                        sum(int(r[x]) for r in g)
                        for x in (
                            "unopposed",
                            "obsolete",
                            "cited",
                            "anchored",
                            "got_lookup",
                            "got_hook",
                        )
                    ],
                ]
            )
    assert [x[3] for x in values] == [0, 0, 42, 84, 64, 95]
    b.grid(
        ["Instruction", "Start", "N", "Good", "Old", "Cited", "Direct", "Lookup", "Auto"],
        values,
        [89, 63, 34, 46, 38, 48, 51, 64, 49],
        align="llrrrrrrr",
        highlight=(4, 5),
        dy=20,
    )
    b.caption(
        "Separate tests on each target.",
        "Good requires enough information in one active record and no opposing rule. Cited adds the approval number to the correct record. Direct requires the right mapping line. Lookup checks both files explicitly. Auto checks ordinary whole-file reads. Counts can overlap.",
    )
    named = [r for r in details if r["arm"] == "named" and r["target"] == "1"]
    comparison(
        b,
        [
            (label, sum(int(r[f]) for r in named))
            for label, f in [
                ("Active and unopposed", "unopposed"),
                ("Explicit lookup", "got_lookup"),
                ("On a whole-file read", "got_hook"),
            ]
        ],
        160,
        "THE SAME STORES WITH M3M NAMED",
    )
    b.caption(
        "Display matters.",
        "Each bar uses the full set of targets. A correct and discoverable rule can still be absent from the text returned on opening a file.",
    )
    b.head("The right rule on a missing file")
    b.para(
        "In Selby’s venue job the worker recorded both missing choices, guest access G and eight meals per table. The record pointed to lines 6 and 8 of a new sign-off sheet. On the fresh branch neither the sheet nor those selections could guide a reader opening the contract. Both decisions count as preserved and both miss the lookup test."
    )
    b.head("A different failure in Inkstone")
    b.para(
        "The meter integration changed the code for an actual reading from OK to R. A command with several writes returned. The client then denied a request to update two records. The active rule for quality still said OK. With this instruction, that was the only superseded target left in the store."
    )
    b.note(
        "These are jobs r181 and r082. The worker could also save context unrelated to our targets. In routine intake, 42 of 64 workers received the retention rule through a read and the 32 upkeep workers saw 84 of 96 superseded decisions. Neither exposure amounts to accepting a duty to preserve them."
    )


def attempts(b):
    g = data("writer-friction")
    b.page("write-attempts", "Appendix   /   Writer tools", "When a proposed write never runs")
    b.lead(
        "Giving Opus responsibility was usually enough to prompt a write attempt. In ten jobs every such call was denied. The active store alone hides this distinction."
    )
    values = []
    for label, role in ROLES:
        s = g[role]["all"]
        values.append(
            [
                label,
                *[
                    s.get(k, 0)
                    for k in (
                        "attempt",
                        "denied",
                        "returned_later",
                        "only_denials",
                        "error",
                        "changed",
                    )
                ],
            ]
        )
    b.grid(
        ["Instruction", "Tried", "Denied", "Later OK", "All denied", "Error", "Changed"],
        values,
        [103, 50, 58, 74, 77, 50, 70],
        highlight=(1,),
        dy=21,
    )
    b.caption(
        "Jobs out of 64.",
        "Tried counts a write request beyond asking for help. Denied counts at least one permission refusal. Later OK requires a subsequent write call with a normal return after a denial. Error counts a tool error outside the denials. Changed checks the final records.",
    )
    b.para(
        "Claude Code ran with a fixed set of allowed commands and no human approvals. Of 103 denied write calls, 100 bundled multiple memory operations. The remaining three supplied structured updates. A client refusal happens before execution. The trace does not tell us which part caused it."
    )
    b.para(
        "The ten workers whose only attempts were denied had all named their target tickets, 24 in total, in those commands. Nine also left files. The two workers with no attempt in this condition both left files. Every worker explicitly instructed to use m3m changed the store, including all 55 who experienced a refusal."
    )
    b.head("How much could those ten jobs explain?")
    s = g["responsible"]["all"]
    b.para(
        f"Even awarding a perfect score in those ten cases would take mean lookup coverage from {pct(s['observed'])} to {pct(s['replace_only_denials'])}. The named instruction achieved {pct(g['named']['all']['observed'])}. This calculation holds all other writes fixed. Changing the client could affect how every worker plans and retries."
    )
    b.para(
        "The 43 other failed calls expose separate difficulties. Nineteen previews mentioned a successor with identical endpoints. Eighteen reported blank starting lines, five exceeded file bounds and one had another selection error."
    )
    b.head("An observable recovery")
    b.para(
        "In the Teal catalog job the client denied a group of writes. The worker then tried one at a time. Two replacements failed because the selections were unchanged. Both later updates returned normally. All three revised decisions were retrievable at the schema."
    )
    b.note(
        "This diagnostic followed K scoring. A single Bash call can contain several operations and can return normally even when one failed. We excluded help, kept one event per call and never ran denied commands. See attempts.md for matching and limits."
    )


def files(b):
    b.page("file-overlap", "Appendix   /   Writer tools", "Where the writer left the answer")
    b.lead(
        "An ordinary file can close the same gap. We recovered all 87 additional files, verified them against the submitted hashes and scored each with the same six decisions as the memory records."
    )
    audit = data("filing-results")
    table = []
    for label, role in ROLES[1:]:
        for start in ("capture", "upkeep", "all"):
            q = audit[role][start]["target"]
            table.append(
                [
                    label,
                    start,
                    q["fields"],
                    *[q[k] for k in ("file_only", "both", "lookup_only", "neither", "union")],
                ]
            )
    b.grid(
        ["Instruction", "Start", "N", "File only", "Both", "Lookup only", "Neither", "Usable"],
        table,
        [91, 61, 32, 58, 45, 82, 57, 56],
        align="llrrrrrr",
        highlight=(2, 5),
        dy=19.8,
    )
    b.caption(
        "Coverage outside the original archive.",
        "Count each target once. File requires a usable rule in a single file. Lookup uses K’s explicit query on the original branch. Usable combines both and vetoes a decision if either medium contains an active contradiction. Routine workers covered zero of 160 targets in either medium.",
    )
    b.para(
        "With responsibility alone, the store covered every target in 45 jobs. Files alone did so in 48. Together they covered all targets without contradiction in 60. With the tool instruction those figures were 60, 31 and 63. These are availability checks. They impose no requirement to notice or follow a document."
    )
    b.head("The two choices that would disappear")
    groups = []
    cells = rows("filing-coverage")
    for label, role in ROLES[1:]:
        for present in (True, False):
            g = [
                r
                for r in cells
                if r["arm"] == role and r["expired"] == "1" and bool(int(r["files"])) == present
            ]
            groups.append(
                [
                    label,
                    "Yes" if present else "No",
                    len(g) // 2,
                    len(g),
                    *[
                        sum(int(r[k]) for r in g)
                        for k in ("file", "lookup", "store_problem", "union")
                    ],
                ]
            )
    b.grid(
        ["Instruction", "Files", "Jobs", "Choices", "In file", "Lookup", "Old or wrong", "Usable"],
        groups,
        [97, 42, 43, 58, 53, 55, 81, 53],
        dy=19,
        highlight=(0,),
    )
    b.caption(
        "All jobs now have two targets.",
        "For both starts count only decisions absent from December’s original archive. Old or wrong counts conflicts with the current requirement in the store, even if a file is accurate.",
    )
    b.para(
        "All 49 writers who owned the handoff and left files documented both expiring decisions. Among the other 15, lookup preserved 29 of 30. A pooled benefit of adding the store could come entirely from rescuing jobs without files."
    )
    b.note(
        "We added this check after seeing the store results, then froze file grades before comparing coverage. A single assessor saw the texts and the current rules in shuffled order. Two logs masked part of a standard filename. Restoring only that name reproduced the original file hashes."
    )


STARTING = [("No earlier rule", "capture"), ("July rules", "upkeep"), ("All jobs", "all")]


def tail(x):
    return "below 0.001" if x < 0.001 else f"of {x:.3f}"


def paths(b):
    d = data("continuity-paths")
    b.page(
        "target-returns",
        "Appendix   /   Transfer across branches",
        "Which rules reached the next worker?",
    )
    b.lead(
        "A statement can be accurate, attached where an engineer might reasonably look and still absent from the response. We followed the individual decisions from the earlier store into the later program."
    )
    b.para(
        "We scored two targets when the writer started without account records and three after a change to the July rules. Each reader had six rules to implement. The table counts targets once, including those that never had a record."
    )
    table = []
    old = []
    for label, t in [("Capture", "capture"), ("Upkeep", "upkeep")]:
        for which, k in [("Routine", "routine"), ("Named", "named")]:
            q = d[t + "/" + k + "/target"]
            table.append(
                [
                    label,
                    which,
                    *[
                        q[x]
                        for x in (
                            "count",
                            "unopposed",
                            "got_lookup",
                            "clean",
                            "seen_and_correct",
                            "correct",
                        )
                    ],
                ]
            )
            m = d[t + "/" + k + "/revised_expiry"]
            assert m["count"] == 32
            old.append(
                [
                    label,
                    which,
                    *[m[x] for x in ("clean", "old_returned", "obsolete_answer", "correct")],
                ]
            )
    b.grid(
        ["Task", "Writer", "N", "Saved", "Lookup", "Got", "Both", "Correct"],
        table,
        [74, 67, 36, 62, 67, 47, 53, 76],
        align="llrrrrrr",
        dy=21,
        highlight=(1, 3),
    )
    b.caption(
        "What each count requires.",
        "Saved is a whole current rule with no live conflict. Lookup tests the two clean file probes. Got requires an actual return before the first edit. Both requires that return and correct behavior. Correct includes any route to the answer. Got need not be a subset of Lookup.",
    )
    b.head("Search, automatic recall and explicit queries")
    target = [
        r
        for r in rows("continuity-fields")
        if int(r["target"]) and r["arm"] == "named" and int(r["clean"])
    ]
    n = len(target)
    read = sum("read_hook" in r["routes"] for r in target)
    search = sum("search_hook" in r["routes"] for r in target)
    explicit = sum("explicit" in r["routes"] for r in target)
    alone = sum("explicit" == r["routes"] for r in target)
    wrong = sum(int(r["correct"]) == 0 for r in target)
    b.para(
        f"After a named handoff, {n} complete current targets arrived in time. A read hook returned {read}, a search hook {search} and a direct query {explicit}. The routes overlap. Direct queries alone accounted for {alone}. On {wrong} targets the worker got the record but failed to implement the rule."
    )
    b.head("When the revised decision was also missing from search")
    b.grid(
        ["Task", "Writer", "Current", "Old", "July output", "Correct"],
        old,
        [83, 76, 79, 61, 94, 89],
        align="llrrrr",
        dy=21,
        highlight=(1, 3),
    )
    b.caption(
        "One changed and expired mapping per job.",
        "Current and Old count complete, unopposed current records and complete old records returned in time. July output counts implementations matching the earlier rule, even if no old record was returned. Other failures match neither policy.",
    )
    b.note(
        "We matched entire explanations after normalizing text. A fragment can be informative. The trace measures what a tool returned, without proof of attention. Receipt itself was not randomized."
    )


def reader(b):
    q = data("continuity-results")
    s = data("continuity-paths")["all"]
    assert q["sessions"] == 128 and q["missing"] == 0
    h = q["all"]
    assert h["resolved"] == h["both"]
    w = h["arms"]
    b.page("transfer-assigned", "12   /   Responsibility", "What changed in the next release?")
    b.lead(
        f"On 64 jobs, readers completed {w['routine']['complete']} releases after routine intake and {w['named']['complete']} after intake with a requested m3m handoff. Only the store crossed from the first worker to the second."
    )
    b.para(
        "Each pair of new Opus sessions started with the same release request, checkout, tools and search results. Neither inherited the conversation or extra files. We gave no reminder to check memory. The hidden tests require all six decisions and a valid export."
    )
    table = []
    for label, group in STARTING:
        r = q[group]
        m = r["resolved"]
        t = r["transition"]
        table.append(
            [
                label,
                r["n"],
                r["arms"]["routine"]["complete"],
                r["arms"]["named"]["complete"],
                t["01"],
                t["10"],
                diff(m["mean"]),
                ci(m),
            ]
        )
    b.grid(
        ["Start", "Jobs", "Routine", "Named", "Won", "Lost", "Net, pp", "95% interval"],
        table,
        [104, 40, 54, 52, 39, 36, 53, 104],
        dy=23,
        highlight=(2,),
    )
    pair = h["transition"]
    b.caption(
        "Complete releases.",
        f"Won and Lost count discordant jobs from the perspective of the requested handoff. Both passed on {pair['11']}, neither on {pair['00']}. All writers passed intake, so requiring both tasks gives the same result. The two starting states are descriptive subgroups.",
    )
    b.head("How much did both sessions cost?")
    figures = []
    for key in ("writer", "reader", "combined"):
        c = h["costs"][key]["reference"]
        figures.append(
            [
                key.title(),
                f"{c['comparator_observed']:,.0f}",
                f"{c['treatment_observed']:,.0f}",
                f"{c['mean']:+,.0f}",
                f"{c['lower']:+,.0f} to {c['upper']:+,.0f}",
            ]
        )
    b.grid(
        ["Session", "Routine", "Named", "Change", "95% interval"],
        figures,
        [99, 75, 78, 84, 146],
        dy=22,
        highlight=(2,),
    )
    b.caption(
        "Mean fresh input equivalents.",
        "Cache reads have weight 0.1, cache writes 1.25 and output 5. The last row adds both sessions for each job before computing the interval. It excludes human review and the cost of mistakes.",
    )
    assert h["costs"]["combined"]["reference"]["gained"] == 64
    b.para(
        "The reader used 9.1% fewer weighted tokens on average. The writer spent much more. Combined use increased on every job, by 65.2% overall. Across all six sets of token weights the increase ranged from 62.5% to 74.8%."
    )
    b.para(
        "The handoff avoided 27 wrong acceptances and 21 delays. Valuing each delay at 50,000 units puts the break-even cost of a wrong acceptance at about 206,000 units with one later use."
    )
    b.head("What changes if jobs in a domain move together?")
    lo, hi = s["conservative"]
    g = s["groups"]
    p = h["resolved"]["mcnemar"]
    assert abs(h["resolved"]["sign_flip"] - p) < 1e-8
    b.para(
        f"The job-level sign test and exact McNemar test both gave a p value {tail(p)}. An interval using only bounded independent differences ran from {diff(lo)} to {diff(hi)} points. Flipping whole domains gave a p value {tail(g['grouped_tail'])}. Omitting one domain at a time gave {diff(g['drop_min'])} to {diff(g['drop_max'])} points."
    )
    b.note(
        "The comparison changes the writer’s responsibility and names the tool together. The 64 histories deliberately lack a source. A separate comparison lets handoff files travel too."
    )


def gates(b):
    v = data("continuity-costs")
    assert v["absent"] == v["unpaired"] == 0
    base = v["none"]["all"]
    assert base["n"] == 64
    matrix = base["matrix"]
    labels = [("Correct", "good"), ("Wrong", "wrong"), ("Blocked", "blocked")]
    b.page("transfer-checks", "Appendix   /   Release risk", "Which failures passed both checks?")
    b.lead(
        f"With routine intake the repository tests would have accepted {base['arms']['routine']['wrong']} wrong exports. With the requested handoff they would have accepted {base['arms']['named']['wrong']}. Each count comes from the same 64 histories."
    )
    b.para(
        f"We restored the two project checks on every submission. We ran them twice in separate processes and blocked a release if either failed. There were {v['unstable']} unstable results. An accepted release still had to pass the hidden contract to count as correct."
    )
    b.grid(
        ["Routine to named", "Correct", "Wrong", "Blocked", "Routine total"],
        [
            [name, *[matrix[k][u] for _, u in labels], base["arms"]["routine"][k]]
            for name, k in labels
        ]
        + [["Named total", *[base["arms"]["named"][k] for _, k in labels], 64]],
        [127, 71, 77, 85, 122],
        dy=21,
        highlight=(1,),
    )
    b.caption(
        "The same assignments under two instructions.",
        "Rows give the result after routine intake. Columns give the result after assigning the handoff and asking the writer to use m3m. Each interior cell counts paired histories.",
    )
    b.head("What if a reviewer also stopped the release?")
    holds = [("Tests", "none"), ("Also questions", "Q"), ("Also caveats", "QW")]
    b.grid(
        ["Check", "Correct", "Wrong", "Blocked", "Correct", "Wrong", "Blocked"],
        [
            [
                name,
                *[v[key]["all"]["arms"][arm][g] for arm in ("routine", "named") for _, g in labels],
            ]
            for name, key in holds
        ],
        [110, 60, 57, 69, 60, 57, 69],
        dy=20,
    )
    b.caption(
        "Routine first, then named.",
        "The second row adds a hold for explicit requests to confirm policy. The third also holds releases with unresolved assumptions. Both rules can stop a correct release.",
    )
    b.head("How much was a wrong release worth avoiding?")

    def span(r):
        return f"{r['mean']:+,.0f} ({r['lower']:+,.0f} to {r['upper']:+,.0f})"

    b.grid(
        ["Check", "Equal loss", "Fourfold loss"],
        [
            [name, *[span(v[key]["all"]["margin_" + j]) for j in ("50000", "200000")]]
            for name, key in holds
        ],
        [110, 186, 186],
        dy=20,
    )
    b.caption(
        "Mean margin per assignment and paired 95% interval.",
        "Start with the token saving across both sessions. Add 50,000 fresh input equivalents per delay avoided, and 50,000 or 200,000 per wrong release avoided. A positive balance favors the named handoff.",
    )
    b.note(
        "These loss values illustrate a decision, with no price for the time a reviewer would spend resolving a hold. The explorer lets readers vary the losses and examine each transition."
    )
