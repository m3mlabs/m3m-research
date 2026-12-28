"""Review queues, assessment repeats, and matching to Git at integration."""

from .layout import DIM, HEAVY, INK, LIGHT, MONO, SANS, TEAL, TW, WARM, WHITE, L, R, data, rows


def overlaps(b):
    panel = rows("attribution-pairs")
    for offset, stable, expected in [(0, False, [9, 44, 11]), (1, True, [7, 42, 8])]:
        cases = [r for r in panel if r["stable" if stable else "original"] == "1"]
        agreed = sum(r["raised"] == r["git10"] == "1" for r in cases)
        git = sum(r["git10"] == "1" for r in cases) - agreed
        review = sum(r["raised"] == "1" for r in cases) - agreed
        assert [git, agreed, review] == expected and len(cases) == sum(expected)
        y = b.y
        if offset == 0:
            b.text(L, y + 10, "Revision decisions found by each route", HEAVY, 9.7, INK)
            b.text(R, y + 10, "COUNT OF RELEASE-JOB PAIRS", MONO, 8.4, DIM, "right")
            y += 20
        b.text(L, y + 15, "Rated twice" if stable else "Original set", SANS, 9.6, INK)
        x = L + 80
        for n, col, txt in zip(expected, (TEAL, LIGHT, WARM), ("Git", "Both", "m3m"), strict=True):
            w = (TW - 80) * n / 64
            b.rect(x, y, w, 23, col)
            b.text(
                x + w / 2,
                y + 15,
                f"{txt} {n}",
                HEAVY,
                9,
                INK if col == LIGHT else WHITE,
                "middle",
                limit=w - 6,
            )
            x += w
        b.y = y + 29


def public(b):
    b.page("change", "07   /   Upkeep on public projects", "Which changes deserve a second look?")
    b.lead(
        "In 952 historical integrations, a line-based Git review and m3m each found decisions the other missed. Reviewing everything that m3m flagged would have required reading the same records many times."
    )
    b.para(
        "An earlier change can still be useful precisely because part of it needs revision. We identified 64 such relationships among 1,924 pairs inspected at likely edit locations. These span 56 later jobs. We then replayed review on each actual integration, including changes beyond the first locations visited."
    )
    overlaps(b)
    b.caption(
        "Overlap on the original judgments.",
        "Git inspected changes with ten lines of context on each side. The m3m route includes confirmed warnings already present at the parent. The second row keeps only revisions judged the same way on a repeat assessment. Both bars use the same count scale.",
    )
    b.head("The price of bringing back an older warning")
    b.para(
        "The 50 warnings absent from the parent drift list included 17 revisions. Git could recover all 17 from changed lines alone. The other 1,356 warnings brought back 38 more revisions. Eleven lay outside even the widest Git window. They brought coverage to seven additional jobs."
    )
    b.para(
        "Keeping all confirmed warnings reached 55 revisions in 1,406 records. Git with three lines of context reached 52 in 229 records. With ten lines it reached 53 in 327. The latter queue recovered every revision that confirmed review missed. Combining the two meant reading 1,496 records for 64 distinct relationships."
    )
    b.head("What is actually being maintained?")
    b.para(
        "We linked a reference to a release and a suggestion to check its tests. The ratings apply to the underlying changes. An old reference can remain true even while its earlier advice needs qualification. An alert can also be worth checking when the old choice still holds."
    )
    b.para(
        "These findings favor a narrow first pass over the work being changed. Keep older warnings accessible for decisions that outlive their original lines. Before imposing an extra review on every edit, test whether anyone acting on that warning averts an error. The next case shows why this question matters."
    )
    b.note(
        "The Git comparisons use the same registered release catalog. Without that filter the ten-line search would show 5,327 commit-job pairs. No one acted on the warnings in this replay. These counts measure attention in records and leave the cost of deciding, repairing and enforcing the rule open."
    )


def review(b):
    b.page("queues", "Appendix   /   Change review", "When old warnings return")
    b.lead(
        "A queue that brought back 1,406 references contained only 367 distinct earlier releases. Showing each release once would have reached 29 of the original 64 revisions. Many of the reasons to revisit a release came later."
    )
    b.para(
        "We held the inventory fixed to the 19,398 eligible pairs at opening. Of these, 18,831 had an admitted pointer. The same historical releases were proposed in one local store and confirmed in another. We compared each integrated change with its first parent on main, recording earlier drift separately. No intervening cleanup was simulated."
    )
    d = data("changes-results")
    assert (
        d["jobs"] == 952 and d["opportunities"] == 18831 and not d["missing"] and not d["unequal"]
    )
    s = data("alert-results")
    x = data("attribution-results")["policies"]
    assert x["raised"]["first"]["original"] == 29 and s["n"] == 2118
    cells = []
    for k, name in [
        ("files", "Registered path touched"),
        ("proposal", "All proposals shown"),
        ("raised", "All confirmed raises"),
        ("unmarked", "Without unchanged mark"),
        ("new", "Absent at parent"),
        ("repeat", "Already pending"),
        ("read_or_review", "Read or confirmed raise"),
    ]:
        q = d["by_method"][k]
        r = s["methods"][k]
        cells.append(
            [
                name,
                f"{q['records']:,}",
                q["jobs"],
                q["distinct"],
                q["labels"]["revise"],
                r["assessments"]["revise"],
                r["assessments"]["preserve"],
            ]
        )
    b.grid(
        ["Review filter", "Records", "Jobs", "Unique", "Of 64", "Revise", "Keep"],
        cells,
        [166, 61, 42, 57, 52, 54, 50],
        highlight=(2, 4),
        dy=20,
    )
    b.caption(
        "Reading the columns.",
        "Unique counts distinct earlier releases. Of 64 uses the original inspection. Revise and Keep include all 194 additional assessments. A read is a simulated opening visit. An alert has access to the whole integration. Reading and reviewing can overlap.",
    )
    b.para(
        "Across 952 integrations, 432 had a confirmed warning. The median was zero, the 95th percentile seven and the maximum 21. Of 1,406 warnings, 1,095 had at least one passage m3m could not locate. Another 33 involved a move with every passage located. Review marked 26 of those unchanged. Dropping those 26 left 1,380 warnings, 1,330 already pending."
    )
    b.para(
        "The proposal list showed 712 additional records. Both stores flagged the same 1,406. Confirmed review reached 51 of the 56 jobs with revisions and missed nine pairs. Dropping any one project placed pair coverage between 85.2% and 88.1%."
    )
    b.para(
        "The assessment of all remaining records added two revisions and 30 decisions worth keeping. In the full confirmed queue, 57 of 1,406 records warranted revision by this rubric. That works out to 24.7 readings per revision. Restricting review to fresh warnings required 2.9 readings per revision at a large cost in coverage."
    )
    b.note(
        "There were 11,457 pending pairs on the parents in the full inventory. Our repeated queue counts the subset raised in a specific integration. A pre-existing warning need never have reached a person. Suppressing every later appearance assumes the earliest review suffices."
    )


def repeat(b):
    b.page("revised", "Appendix   /   Change review", "How stable are the revision labels?")
    s = data("alert-results")
    assert s["total_repeated"] == 192 and s["exact"] == 156 and s["repeated_revision"] == 57
    b.lead(
        "The same assessor judged 57 of 64 decisions as revisions a second time. Two more revisions appeared among 128 comparisons previously in other categories. We kept the original ratings for every comparison."
    )
    b.para(
        "We mixed all 64 earlier revisions with 64 preserve, 32 lead and 32 unrelated cases, sampled by a fixed hash within category, plus 180 unassessed pairs. The display concealed earlier grades and routes. The assessor could remember examples. Fourteen other additions already had a grade in a separate review."
    )
    cross = s["agreement"]
    cols = ["revise", "preserve", "pointer", "unrelated"]
    b.grid(
        ["First judgment", "Revise", "Keep", "Lead", "Unrelated", "Total"],
        [
            [label] + [cross[k].get(c, 0) for c in cols] + [sum(cross[k].values())]
            for k, label in zip(cols, ("Revise", "Keep", "Lead", "Unrelated"), strict=True)
        ],
        [140, 70, 58, 58, 96, 60],
        dy=19,
        highlight=(0,),
    )
    b.caption(
        "Second judgment by column.",
        "Exact agreement was 156 of 192. These classes were deliberately sampled at different rates. Earlier decisions sometimes contain both an invariant and a choice that needs revision.",
    )
    b.head("The nine revisions outside confirmed raises")
    details = [
        (367, "pub.dev 8796", "Preserve an empty named link target"),
        (46, "dprint 404", "Keep parentheses around a commented parameter"),
        (71, "dprint 428", "Place the colon independently of the question mark"),
        (144, "Moto 7835", "Sort by index keys before table keys"),
        (228, "JuliaSyntax 261", "Name the unexpected comma in the error"),
        (56, "JuliaSyntax 317", "Include the offending byte in the diagnostic"),
        (9, "JSON schema 183", "Encode a homogeneous tuple with one item schema"),
        (225, "Serverless 4925", "Use the supplied ID for a shared API"),
        (129, "Serverless 6192", "Guard an absent claims array before checking length"),
    ]
    z = {r["number"]: (r["id"], r["earlier"]) for r in rows("alert-ratings")}
    info = {(r["id"], r["earlier"]): r for r in rows("attribution-pairs")}
    out = []
    for n, name, reason in details:
        m = info[z[str(n)]]
        assert m["raised"] == "0" and m["original"] == "1" and m["proposal"] == "1"
        route = next(v for v in (0, 3, 10) if m["git" + str(v)] == "1")
        out.append(
            [
                name + ("*" if m["stable"] == "0" else ""),
                reason,
                route,
                "Yes" if m["automatic"] == "1" else "No",
            ]
        )
    b.grid(
        ["Integration", "Earlier rule to reconsider", "Git", "Read"],
        out,
        [105, 291, 37, 49],
        dy=17.3,
        size=8.55,
        align="llrr",
    )
    b.caption(
        "All nine were visible in proposal review.",
        "The registered text was unchanged in each case. Git gives the smallest tested context radius reaching the release. Read marks five also returned at opening. An asterisk marks the two that the repeat assessment classified as preservation.",
    )
    b.para(
        "For example, the JSON schema change still needed its argument helper, but a tuple with one repeated element type now required a different schema. A reviewer could see either continuity or revision depending on which earlier choice they evaluated."
    )


def attribution(b):
    b.page("git-review", "Appendix   /   Git at integration", "How far from the edited line?")
    b.lead(
        "A reviewer with a catalog of earlier releases could often find the right ones by asking who last changed just a few lines. Even with the same reading allowance, recency on its own did much worse."
    )
    g = data("attribution-results")
    assert g["work"]["files"] == dict(paths=664, binary=0, insert_only=134, no_hunks=0)
    b.para(
        "We used the actual integration and its first parent on 664 paths that appeared in earlier admitted selections. We attributed every deleted or replaced line with Git, then extended each side by three or ten lines. Pure insertions, including 134 whole path changes with no deletions, contribute only surrounding lines. We checked each line against the original file and counted overlapping regions once."
    )
    b.grid(
        ["Context", "Lines", "Owners", "Filed", "Revise", "Recent", "Joint", "Once"],
        [
            [
                label,
                f"{g['work']['work'][str(r)]['lines']:,}",
                f"{g['work']['work'][str(r)]['commits']:,}",
                g["policies"]["git" + str(r)]["all"]["records"],
            ]
            + [
                g["policies"][k + str(r)][f]["original"]
                for k, f in [
                    ("git", "all"),
                    ("recent", "all"),
                    ("priority", "all"),
                    ("git", "first"),
                ]
            ]
            for r, label in [(0, "Exact"), (3, "Three"), (10, "Ten")]
        ],
        [76, 54, 67, 56, 58, 60, 54, 57],
        dy=23,
        highlight=(1,),
    )
    b.caption(
        "First-parent attribution.",
        "Owners counts distinct commits per job before filtering. Filed counts earlier releases with attribution on a file they registered. Revise is coverage of the original 64 by that queue. Recent and Joint have the same per-job count. Once keeps just the first display of each release in integration order.",
    )
    b.para(
        "At each allowance, Recent selects the newest eligible releases on those files. The joint rule prioritizes new m3m warnings, then attributed line count, then recency. It recovered the same number of revisions as attribution. Adding every new warning expanded the queues to 119, 232 and 329 records without adding a revision."
    )
    b.head("What a wider search buys")
    b.para(
        "Expanding to three lines added 12 revisions and 116 records. The next seven lines added 98 records and one more revision. The three ranges found 39, 49 and 49 of the 57 revisions rated twice. Omitting one project at a time, three-line coverage ranged from 77.4% to 83.9% of the original revisions remaining."
    )
    b.para(
        "Confirmed warnings found eleven revisions that Git missed at ten lines. Ten had at least one unlocated passage. Eight still qualified as revisions on reassessment. All eleven came from the 1,356 already pending alerts, 600 of which appeared unrelated to the later task."
    )
    b.note(
        "This follow-up used the observed review results to choose a stronger comparator. The evaluation rewards recovery of a particular release. Another change, an issue, tests or the code itself may preserve the same point. Repeatedly reading a large diff can cost more than reading a short warning."
    )
