"""Cited changes. Keep the mechanical ranking separate from what could be read."""

from .layout import ci, data, diff, link, rows

LABEL = "Appendix   /   Recognizing a prior change"
ARMS = ("excerpt", "note", "source", "both")
NAMES = ("Excerpt", "Saved note", "Source", "Source + note")
PERIODS = ("past", "recent")


def main(b):
    s = data("slate-results")
    joint = data("slate-joint")["main"]
    b.page("shortlist", "13   /   Public histories", "A pointer can lose the reason")
    b.lead(
        "A short note sometimes helped a reviewer recognize which earlier change to inspect. Even then, the note could leave out the reason a future developer would want to know."
    )
    b.para(
        "Take all 986 engineering references. We hid the later message and used the patch to retrieve five earlier changes. A fresh Qwen4 reader saw their subjects and paths, with one of the four displays below. The reader picked one change to check. We credited the change the developer actually cited. Other answers can be useful."
    )
    body = []
    for k, label in zip(("git", *ARMS), ("Original Git ranking", *NAMES), strict=True):
        a, c = [s[p]["frame"]["methods"][k]["top"] for p in PERIODS]
        cells = [joint[p]["used"][k]["joint"] if k != "git" else "—" for p in PERIODS]
        body.append([label, a, c, *cells])
    assert body[1:] == [
        ["Excerpt", 281, 108, 48, 48],
        ["Saved note", 307, 105, 47, 38],
        ["Source", 306, 108, 57, 46],
        ["Source + note", 306, 111, 50, 47],
    ]
    b.grid(
        ["Display", "Earlier", "Later", "Earlier + point", "Later + point"],
        body + [["Possible cases", 739, 247, 111, 86]],
        [148, 68, 68, 101, 97],
        dy=23,
        highlight=(1, 2),
    )
    b.caption(
        "First choice and the point at stake.",
        "Earlier covers 2021–2025, later the available part of 2026. The last two columns require both a correct choice and direct support for a particular reason or goal in that option, among the 197 later messages that sustained or qualified it. The source is a longer excerpt of the earlier log and patch. Missing targets score zero.",
    )
    b.para(
        "The note gained 50 first choices over the short excerpt and lost 24 in the earlier period. Django accounted for 23 of the net 26. The later comparison went the other way by three. Giving the note alongside the longer source gained 23 and lost 23 earlier, then gained ten and lost seven."
    )
    b.para(
        "The excerpt has a built-in advantage on content. We asked for the first explicit reason in the old message or, failing that, its first checkable goal. The excerpt contained the very line we cited on 324 of 343 distinct sources. A writer asked for a general handoff could reasonably emphasize something else."
    )
    b.para(
        "For example, the Vyper note said that event calls required keywords. Its author mentioned a warning. The underlying change still allowed positional arguments while users migrated. Every reader found the change. A check on the chosen revision alone would have counted all four as equally good."
    )
    b.note(
        "Keep a short cue tied to evidence the next worker can inspect. Opening the longer source for every note chosen would have made the full point available on 104 of the 197 cases, against 85 with the note alone. We did not observe that extra read or test a repair here."
    )


def methods(b):
    s = data("slate-results")
    assert [s[p]["frame"]["reached"] for p in PERIODS] == [452, 154]
    b.page("shortlist-method", LABEL, "How a reviewer chose among five")
    b.lead(
        "The new patch itself was visible. Its message, the developer’s choice and the assessor’s description of the previous decision were hidden. The model had no tools in this test."
    )
    b.head("Who got a choice?")
    b.para(
        "Four Git lists supplied the same five changes in every condition. In the earlier period the target appeared in 452 of 739 lists. Later it appeared in 154 of 247. We skipped inference on the other 380 and charged misses throughout. This saves research cost when we know the answer. A working reviewer could not know which lists to skip."
    )
    b.head("One writer per distinct candidate")
    b.para(
        "At integration the local four-bit Qwen4 writer saw the project, up to 48 tokens of subject, 48 of paths, 192 more of message and 384 of patch. It had no later input. We asked for at most 50 words on what changed, why if known and what to check next. We preserved caps and mistakes. The same generated text followed the revision into any other lists."
    )
    b.grid(
        ["Display", "After each subject and path list"],
        [
            ["Excerpt", "First 96 tokens at most from the earlier message body and patch"],
            ["Saved note", "First 96 tokens at most from the earlier worker’s answer"],
            ["Source", "The full message and patch portions the writer had"],
            ["Source + note", "Those same portions, then the saved note"],
        ],
        [112, 370],
        align="ll",
        dy=23,
    )
    b.caption(
        "Limits include truncation markers.",
        "The reader saw the project and up to 1,024 tokens from the beginning and end of the new patch. The displays share the same headers. The writer’s suggestion to check something can go beyond the original evidence.",
    )
    b.head("One question in two orders")
    b.para(
        "The fresh reader chose which earlier change to inspect first for a regression, compatibility constraint or precedent. We shuffled the list, then reversed and renumbered it. We took the probability of each digit conditional on the five digits, mapped back to the revisions, averaged the two distributions and chose the largest value. No averaged top scores tied."
    )
    b.note(
        "The writer and reader used the same model with reasoning disabled. Repeating 24 scheduled reader computations gave identical scores. This checks execution. The answer can still change if the order or prompt changes. Voluntary recall and code correctness require other tests."
    )


def estimates(b):
    s = data("slate-results")
    b.page("shortlist-estimates", LABEL, "A gain concentrated in one project")
    b.lead(
        "Replacing a short excerpt with a note improved first choices by 3.5 points on earlier changes. The result depends heavily on how we count projects."
    )
    items = []
    for p in PERIODS:
        for k, label in (("note", "Note vs excerpt"), ("both", "Add note to source")):
            a = s[p]["frame"][k]
            items.append(
                [
                    ("Earlier" if p == "past" else "Later") + "  ·  " + label,
                    a["changed"],
                    a["gained"],
                    a["lost"],
                    diff(a["mean"]),
                    ci(a),
                    f"{a['sign_flip']:.3f}",
                ]
            )
    b.grid(
        ["Change", "Switch", "Gain", "Loss", "Net", "Interval", "Exact p"],
        items,
        [165, 50, 40, 40, 47, 88, 52],
        highlight=(0,),
        dy=23,
    )
    b.caption(
        "Points per 100 later changes.",
        "Switch counts changed first choices, even if both missed. Paired t intervals use 97.5% on each of the two earlier comparisons and 95% on each later diagnostic. The last column gives a two-sided exact paired test. All scheduled choices were available.",
    )
    b.para(
        "The first estimate uses 739 later changes linked to 620 distinct sources in 38 projects. With one vote per project the difference was +2.6 points. Six projects improved, three worsened and 29 tied. A sign reversal of whole projects gave p = 0.336. Dropping one project at a time gave +1.2 to +3.9 points. Neither earlier contrast cleared the common 40-comparison check."
    )
    b.grid(
        ["Subset", "Jobs", "Found", "Git", "Excerpt", "Note", "Source", "Both"],
        [
            [title, d["n"], d["reached"], *[d["methods"][k]["top"] for k in ("git", *ARMS)]]
            for title, p, key in [
                ("Initial", "past", "initial"),
                ("Remaining", "past", "reserve"),
                ("Excluding Django", "past", "other"),
                ("First per source", "past", "once"),
                ("2026 excluding Django", "recent", "other"),
                ("2026 first per source", "recent", "once"),
            ]
            for d in [s[p][key]]
        ],
        [130, 46, 51, 42, 58, 46, 58, 51],
        dy=20,
        highlight=(2, 4),
    )
    b.caption(
        "Sources and projects recur.",
        "Found counts cited changes in the first five. The remaining columns count first place. Among the earlier 452 reachable cases, the note gained 5.8 points over the excerpt (95% interval 2.0 to 9.5). Among the later 154 it lost 1.9 (−7.8 to +3.9).",
    )
    b.note(
        "Adding a note to the source gave −2.7 points with equal project weight earlier and −2.5 later. The later note versus excerpt estimate with equal weight was +0.5. No project resampling can remove the dependence on one reader, one list generator and histories selected for explicit citations."
    )


def choices(b):
    s = data("slate-results")
    b.page("shortlist-ranks", LABEL, "Reversing the five choices")
    b.lead(
        "A reader seeing exactly the same five items could choose a different one when the order changed. For notes this happened on 149 of the 606 lists."
    )
    rows_ = []
    for p, era in zip(PERIODS, ("Earlier", "Later"), strict=True):
        for k, display in zip(("git", *ARMS), ("Git", *NAMES), strict=True):
            x = s[p]["frame"]["methods"][k]
            rows_.append(
                [
                    era + "  ·  " + display,
                    x.get("top0", "—"),
                    x.get("top1", "—"),
                    x.get("flip", "—"),
                    x["top"],
                    x["two"],
                    f"{x['mrr']:.3f}",
                ]
            )
    b.grid(
        ["Option", "Order 1", "Order 2", "Changed", "First", "Top two", "MRR"],
        rows_,
        [147, 54, 54, 64, 47, 60, 56],
        dy=19,
        highlight=(2, 7),
    )
    b.caption(
        "Original and reversed orders.",
        "Order 1 and Order 2 count correct first choices in each direction. Changed counts any change of selection. First, Top two and mean reciprocal rank (MRR) use the average probability after realignment. A first choice earns one, second earns half and so on, with zero for missing candidates.",
    )
    b.para(
        "With notes, 107 reversals changed whether the first choice was correct. Among 4,848 reader calls before the repeat check, 46 put less than half the model’s probability on these five digits. Twenty-seven of those calls used both the long source and the note. A free answer could have done something else."
    )
    b.head("A short query can carry a long clue")
    b.para(
        "Four earlier and three later visible queries contained a recognizable source identifier. Removing them gave 277 first-place hits against 303 with notes earlier, and 106 against 102 later. A reader could still recognize other text. Four earlier lists had a candidate with an equal or later timestamp. All were earlier by ancestry."
    )
    b.note(
        "The earlier tasks without overlapping paths yielded only four selectable targets and two hits with each display. Later there were none. Changing the reader cannot repair this part of the search."
    )


def contents(b):
    r = data("slate-support")
    b.page("shortlist-support", LABEL, "What survived 96 tokens?")
    b.lead(
        "All four presentations contained the title and paths. That alone carried 128 of 156 goals, but only 17 of 187 reasons. A note often made a missing reason clearer and still left part of it out."
    )
    body = []
    for key, title in (("R", "Reasons"), ("G", "Goals")):
        d = r["by_type"][key]
        for kind, label in zip(
            ("header", "excerpt", "note", "source"),
            ("Header", "Excerpt", "Saved note", "Source"),
            strict=True,
        ):
            x = d[kind]
            body.append(
                [
                    title + "  ·  " + label,
                    d["n"],
                    *[x["counts"].get(c, 0) for c in "DPNC"],
                    x["distortions"],
                ]
            )
    b.grid(
        ["Text with header", "Cases", "Full", "Part", "None", "Contrary", "Distorted"],
        body,
        [150, 55, 48, 47, 51, 65, 66],
        highlight=(2, 6),
        dy=20,
    )
    b.caption(
        "One earlier statement per source.",
        "The first four judgments divide each row. Distortion is separate. It flags a material change of scope, polarity, reason or fact. A suggestion or an omission alone did not qualify. There were no indeterminate judgments. The assessment does not screen for unrelated errors.",
    )
    b.para(
        "On 198 items the header alone lacked the full point. Adding an excerpt supplied 181, the longer source 193 and a note 93. Between the two short displays, 233 carried the full point either way, five gained it only with the note, 93 only with the excerpt, and twelve lacked it in both."
    )
    b.para(
        "A display could carry conflicting statements. Two source displays and one note included both the point and contrary evidence. In three further cases a contrary note accompanied direct support from the source. Across the 383 appearances of these 343 records, combining both texts left a conflict or mixed evidence six times."
    )
    b.note(
        "These are comparisons against one selected proposition in the earlier message. A note could faithfully identify a different risk. A full quotation could preserve a statement a later patch should reverse."
    )


def selected(b):
    r = data("selected-lines")
    s = data("slate-support")
    assert [s[k] for k in ("n", "exact", "direct", "distortion")] == [138, 137, 138, 137]
    b.page("shortlist-assessment", LABEL, "How the assessor chose the point")
    b.lead(
        "A note was more likely to preserve a point that the writer could see near the beginning. Our choice of an early point also made the ordinary excerpt hard to beat."
    )
    b.para(
        "We examined the first explicit dependency, explanation, risk or assumption in the earlier message, falling back to the first checkable goal. After seeing the results, we checked where the entire cited line occurred, trimming only outside whitespace. The line can be part of a longer claim."
    )
    table = []
    for k, title in (
        ("copied", "Excerpt includes cited line"),
        ("other", "Line absent or cut"),
        ("fits", "Note fits"),
        ("clipped", "Note cut"),
        ("additional", "Header incomplete"),
        ("given", "Header sufficient"),
    ):
        z = r["original"]["all"][k]
        table.append([title, z["n"], *[z["direct"][a] for a in ("excerpt", "note", "source")]])
    b.grid(
        ["Conditions", "Cases", "Excerpt", "Note", "Source"],
        table,
        [201, 62, 75, 68, 76],
        dy=20,
        highlight=(1,),
    )
    b.caption(
        "Full support under different conditions.",
        "Each pair of rows divides all 343 sources. Clipping depends on the writer and the material. Among 17 reasons whose cited line did not appear intact in the excerpt, the note carried seven, the excerpt three. The small selected group cannot establish a reversal.",
    )
    b.head("What was hidden")
    b.para(
        "One AI assessor read all 1,372 displays in mixed order with the earlier claim visible. The reading view hid the display label, alternate versions, later work and ranks. Style could reveal condition. The same assessor had read the original messages. Of 138 repeat judgments, 137 matched the five-way grade and all agreed on full support. A separate distortion flag changed once, taking 16 cases to 15."
    )
    b.para(
        "A formatting check while reading item 701 showed the earlier assessment of another display of that source, item 494, and opening grades. We kept every judgment. Dropping the Xarray source gave 325 full excerpts and 238 notes in 342. Also dropping every source in the first 14 readings gave 313 and 230 in 330. The original grades were sealed before we opened the reader choices."
    )
    b.note(
        "No identical same-source displays were available to check. The repeated reading tests consistency within one assessor who could recognize the examples. Cross-assessor agreement remains unknown."
    )


def joint(b):
    group = data("slate-joint")["main"]
    probe = data("selected-lines")["original"]
    b.page("shortlist-joint", LABEL, "What would a reader need to open?")
    b.lead(
        "Finding a source is useful if the reader can check it. With the notes, doing that could have restored the missing point in 19 of 197 cases. We observed which revision was selected, then checked its contents ourselves."
    )
    body = []
    for p, period in zip(PERIODS, ("Earlier", "Later"), strict=True):
        t = group[p]["used"]
        for k, title in zip(ARMS, NAMES, strict=True):
            r = t[k]
            opened = probe[p][k]["open"]
            body.append(
                [
                    period + "  ·  " + title,
                    t["n"],
                    r["present"],
                    r["chosen"],
                    r["joint"],
                    r["generous"],
                    opened,
                ]
            )
    b.grid(
        ["Display", "Cases", "Visible", "First", "Both", "Looser", "Open"],
        body,
        [148, 51, 57, 50, 56, 62, 58],
        dy=20,
        highlight=(1, 5),
    )
    b.caption(
        "First choice plus support.",
        "The old point was sustained or qualified. Visible requires the cited option to be in the five with direct support. Both also requires first place. Looser counts first place with at least partial support. Open counts first place with full support in the longer source, regardless of which short display was shown.",
    )
    b.para(
        "The strict joint count for the note was 47 against 48 for the earlier excerpt. Eight entered the joint count, nine left and 39 passed both. In 2026 the counts were 38 against 48. Three entered, 13 left and 35 passed both. Ten of those 13 left because the choice was still correct but the note supplied only a partial point."
    )
    b.para(
        "Across both periods, the 160 sustained statements gave 77 joint hits with excerpts and 65 with notes. The 37 qualifications gave 19 and 20. A qualification especially calls for opening the later record. Acting on a faithful summary of the original claim alone can preserve a rule beyond its lifetime."
    )
    b.note(
        "Across 197 cases, accepting partial leads gives 103 with the note and 100 with the excerpt. Requiring full support gives 85 and 96. Outside Django the strict counts are 47 and 56 in 120. In 69 of 197, no display could succeed because the cited source never appeared."
    )


def costs(b):
    s = data("slate-results")
    c = s["costs"]
    assert (c["writers"], c["appearances"], c["repeated_sources"]) == (2409, 3030, 359)
    b.page("shortlist-cost", LABEL, "The cost of making a shorter list")
    b.lead(
        "The five compact notes saved about a million reader input tokens relative to the long sources, counting each list once. The writers had already read 1.35 million to make them."
    )
    b.para(
        "We paid for one early write per distinct candidate that reached any of the 606 lists, an optimistic calculation that assumes perfect foresight of demand. Of 2,409 candidates, 2,050 appeared only once. One appeared 31 times. We reused its answer throughout."
    )
    body = []
    for k, label in zip(ARMS, NAMES, strict=True):
        reads = sum(s[p]["frame"]["methods"][k]["tokens0"] for p in PERIODS)
        repeats = sum(s[p]["frame"]["methods"][k]["tokens1"] for p in PERIODS)
        writer = k in ("note", "both")
        body.append(
            [
                label,
                f"{reads:,}",
                f"{repeats:,}",
                f"{c['write_input'] if writer else 0:,}",
                f"{c['write_output'] if writer else 0:,}",
            ]
        )
    b.grid(
        ["Display", "One read", "Reverse", "Writer in", "Writer out"],
        body,
        [119, 93, 90, 89, 91],
        dy=23,
        highlight=(1, 2),
    )
    b.caption(
        "Local tokens across the actual lists.",
        "Original and reversed readings were both required for the reported rankings. The repeat check added 62,991 input tokens. Reading used one forward pass per order, with no decoding. The two note conditions share one set of writers.",
    )
    b.para(
        "With one order the notes saved 997,375 reader tokens against the source and 50,074 against the excerpt. The corresponding writer input was 1,353,268 tokens and the output 198,503. The comparison can change with reuse, caching, more reader passes or a different price on decoding. None of these counts includes running search."
    )
    b.head("A ceiling is different from an equal length")
    b.para(
        "Of 2,409 notes, 242 used all 128 generation tokens, 542 were shortened for display and 241 exceeded the requested 50 words on display. None was empty. The notes used 183,161 visible tokens before their headers and repetition. The excerpts used 223,472. Of those, 2,378 excerpts had been shortened."
    )
    b.note(
        "In the 606 reachable pairs, 145 visible queries, 46 earlier message bodies and 548 earlier patches were shortened. Only 37 earlier and 13 later pairs escaped all three limits. The long display is still a sample of the historical evidence."
    )


def lexical(b):
    s = data("slate-lexical")
    b.page("shortlist-lexical", LABEL, "Would matching words suffice?")
    b.lead(
        "Counting words shared with the patch also favored the generated notes over short excerpts in the earlier period. That advantage vanished in the later period. A first-choice gain alone cannot show that the reviewer understood a decision."
    )
    b.para(
        "For each distinct query word we gave one point divided among the options containing it. We counted sequences of at least three ASCII letters or digits, omitting numbers and long hexadecimal identifiers. We used the same visible texts without option numbers. All 606 cited options shared at least one term with the query even in the header alone."
    )
    body = []
    for p, period in zip(PERIODS, ("Earlier", "Later"), strict=True):
        for k, label in zip(("header", *ARMS), ("Header", *NAMES), strict=True):
            d = s[p][k]
            body.append(
                [
                    period + "  ·  " + label,
                    d["one"],
                    d["top_ties"],
                    f"{d['fair']:.1f}",
                    d["git"]["gains"],
                    d["git"]["losses"],
                    d["reader"]["gains"] if k != "header" else "—",
                    d["reader"]["losses"] if k != "header" else "—",
                ]
            )
    b.grid(
        ["Word match", "Top", "Ties", "Fair", "Git +", "Git −", "Q +", "Q −"],
        body,
        [147, 45, 44, 57, 48, 48, 45, 48],
        dy=19,
        highlight=(2, 7),
    )
    b.caption(
        "Wins and losses of word matching.",
        "Top gives first choices with ties broken by Git. Fair gives expected hits under random ties. The final columns count gains and losses against Git and the Qwen4 reader on the same inputs. All 739 earlier and 247 later cases count, including the same automatic misses.",
    )
    b.para(
        "With notes the word rule gained 83 and lost 42 earlier against the excerpt. The later comparison gained and lost 21. Adding a note to the source changed correct totals from 201 to 200 and 69 to 70. Longer displays can share more terms by construction."
    )
    b.note(
        "The Git ranking had access to much more history and to line attribution. Qwen4, given only the short options with notes, gained 127 and lost 28 against word matching in the earlier period, then gained 49 and lost six. These comparisons do not isolate what features the model used."
    )


def examples(b):
    items = rows("slate-choices")

    def pair(prefix, name, old, new, order, marks):
        r = next(t for t in items if t["older"].startswith(prefix))
        assert r["project"] == name and r["identifier"] == "0"
        assert "".join(r[a] for a in ("git", *ARMS)) == order
        assert "".join(r["mark_" + a] for a in ("header", "excerpt", "note", "source")) == marks
        url = f"https://github.com/{name}/commit/"
        return link(url + r["older"], old), link(url + r["id"], new)

    b.page("shortlist-examples", LABEL, "Three correct first choices")
    b.lead(
        "The same success on a citation test can mean three different things. These examples were selected after scoring to show the differences."
    )
    left, right = pair(
        "868e1d22",
        "pytest-dev/pytest",
        "extended a warning filter",
        "related correction",
        "53111",
        "DDDD",
    )
    b.head("Pytest   /   The note helped find a goal already in the title")
    b.para(
        f"A developer {left} so it would stay in force through more of the run. A {right} 525 days later concerned a warning promoted to an error. The cited change came fifth in the Git results and third with the short excerpt. With the saved note it came first, as it did with the longer source. The title already gave the goal. Distinguishing the right candidate mattered."
    )
    left, right = pair(
        "cee0b1be", "systemd/mkosi", "removed some caching", "follow-up", "13111", "PDPD"
    )
    b.head("mkosi   /   The right file, half the point")
    b.para(
        f"The project {left} for quick steps so users could change settings without rebuilding from scratch. Eight days later the {right} restored an exception for a cached initial RAM disk. Git placed the old change first, the excerpt third and the note first. The note listed steps and ended at the display limit. It left out the reason. The ordinary excerpt contained it."
    )
    left, right = pair(
        "ebe3c0cc",
        "vyperlang/vyper",
        "introduced keyword arguments",
        "improved the warning",
        "11111",
        "NDCD",
    )
    b.head("Vyper   /   A stricter rule than the developer intended")
    b.para(
        f"Vyper {left} when constructing events. Users could keep the positional syntax while migrating and receive a warning. The note called keywords mandatory while mentioning a warning for the old syntax. A developer {right} 136 days later. Every ranking method in the experiment with the language model selected the correct revision."
    )
    b.para(
        "Each of these notes led to the cited change in both display orders. Every one of the longer sources supported the selected point. A user who opens the evidence has a way to check the summary. Recording only that the right change was retrieved would miss both the omission and the stronger rule."
    )
    b.note(
        "The linked developer messages supply the historical account. The notes are Qwen4 outputs. These cases do not show how a developer or an agent would actually edit the code after reading them."
    )
