"""Volunteered records left after implementing an exporter."""

import json

from .layout import DATA, data, rows


def capture(b):
    b.page("ic_notes", "11   /   Capture after implementation", "What survives a broken link?")
    b.lead(
        "When assigned the export itself, Astra linked all six approvals in every job with a complete archive and no prior summary. How much could a reader reconstruct from those notes alone?"
    )
    b.para(
        "We audited proposals at the end of the original release sessions. These 128 workers started with four background records. Every implementation passed. The two agreement rules are the ones at risk in histories where an archive expires."
    )
    d = data("implementation-results")

    def group(key):
        return [d["jobs"]["archive-full-" + a][key] for a in ("astra", "opus")]

    values = [
        ["Added a proposal", *group("wrote")],
        ["Linked all six current approvals", *group("all_attached")],
        ["Stated at least one complete rule", *group("any_rule")],
        ["Stated both agreement rules", *group("agreement")],
        ["Stated all six rules", *group("all_rules")],
        ["All six, crediting even partial statements", *group("all_generous")],
    ]
    assert [x[1:] for x in values] == [[n, 0] for n in (64, 64, 52, 31, 8, 44)]
    b.grid(
        ["What the worker left", "Astra / 64", "Opus / 64"],
        values,
        [276, 103, 103],
        highlight=(1, 4),
    )
    b.caption(
        "Release audit.",
        "A job can contain several proposals. Each rule must be usable from a single proposal. An account can be identified by a direct link to its exporter or contract. The last row gives even a warning about a changed field full credit.",
    )
    b.head("A reader still needs the key")
    r = json.loads((DATA / "implementation-cards.jsonl").read_text().splitlines()[332])
    assert (
        r["reason"].startswith("Rate uses P/O/S, replacing July T1/T3/T2.")
        and r["fields"][1]["ref"] == "F6357-83"
    )
    b.para(
        "In the Meadow job the worker wrote “Rate uses P/O/S, replacing July T1/T3/T2.” It linked the exporter, account registry and approval F6357-83. A reader with the source can check that P means peak, O means off-peak and S means standard. We counted this as partial because the note leaves that assignment implicit. The five other notes give complete rules."
    )
    q = d["fields"]["archive-full-astra"]
    assert [
        q[k]
        for k in ("added", "with_source", "with_export", "with_mapping", "incomplete", "with_ref")
    ] == [220, 220, 220, 0, 90, 0]
    b.para(
        "Of Astra’s 384 decisions, 220 had a complete instruction, 90 a partial one and 74 neither. All 220 complete instructions linked to the exporter and the right approval. None also covered the matching schema line or spelled out the current ticket number in the text."
    )
    b.head("Two ways a handoff can fail")
    b.para(
        "A precise reference can be enough while its source remains available. It buys less if the source expires. Conversely a self-contained note on the exporter could miss an engineer who reads the schema on another branch. Evaluating one property without the other misses the tradeoff."
    )
    b.note(
        "The model and client combinations worked on different random histories. These volunteered proposals were never tested in a new reader session. The next study gives an earlier worker responsibility for a later handoff."
    )


def upkeep(b):
    b.page("ic_revision", "Appendix   /   Release proposals", "Two instructions for the same field")
    b.lead(
        "With complete archives and a July record, every one of 192 revised decisions was implemented correctly. In 61 cases a new, correct explanation and the original obsolete instruction both appeared in the final list."
    )
    d = data("implementation-results")
    cells = []
    for k, label in [
        ("old-full-astra", "Full   /   Astra"),
        ("old-full-opus", "Full   /   Opus"),
        ("old-expired-astra", "Expiry   /   Astra"),
        ("old-expired-opus", "Expiry   /   Opus"),
    ]:
        q = d["revised"][k]
        cells.append(
            [
                label,
                *[
                    q[j]
                    for j in ("n", "code", "original", "conflict", "renewed", "stale_after_success")
                ],
            ]
        )
    assert [r[1:] for r in cells] == [
        [96, 96, 84, 61, 9, 84],
        [96, 96, 75, 0, 21, 75],
        [48, 28, 48, 23, 0, 28],
        [48, 30, 46, 1, 2, 28],
    ]
    b.grid(
        ["Revisions", "Fields", "Passed", "Old text", "Both", "Clean", "Pass + old"],
        cells,
        [124, 49, 55, 64, 57, 58, 75],
        highlight=(0,),
    )
    b.caption(
        "Three revised fields per job.",
        "Old text tracks the original proposal. Both requires complete current and obsolete advice. Clean requires new, correct advice with no conflicting proposal. Pass + old combines correct implementation with surviving obsolete guidance. Columns overlap.",
    )
    h = d["jobs"]["old-full"]
    assert (h["n"], h["revised_still_old"], h["any_conflict"], h["clean_revised"]) == (
        64,
        53,
        27,
        9,
    )
    b.para(
        "Across the 64 jobs with full sources, 53 retained obsolete instructions, 27 included both versions for a field and nine had clean replacements on every revision. A new explanation appeared more often with Astra, but seven Opus jobs and two Astra jobs left clean replacements for all three revisions."
    )
    b.head("What expiry changed")
    q = d["missing_revision"]["old-expired"]
    assert [q[k] for k in ("n", "old_code", "original", "old_again", "added")] == [32, 27, 32, 6, 0]
    stale = [v for v in rows("implementation-fields") if v["old_again"] == "1"]
    assert len(stale) == 6 and all(v["old_code"] == "1" and v["expired"] == "1" for v in stale)
    b.para(
        "Each of the 32 expiry jobs with July records lost the source of one revision and one unchanged rule. All 32 retained the obsolete proposal. On 27 the executable result matched it. In six, all Astra, a new proposal also restated the old operation. All six implemented it."
    )
    b.para(
        "For example, a worker recorded the Willow threshold of 200,000 cents with a warning to verify the absent approval. October had lowered it to 100,000. This is a defensible description of the source that remained. As an instruction for the current release it is obsolete."
    )
    b.para(
        "Of the 64 decisions with expired sources in that group, 11 gained complete new current advice, all for unchanged rules. Eight had partial advice. Without a July proposal, no worker added a complete rule for either missing decision in any of 64 expiry jobs."
    )
    b.head("Can a proposal be correct when the submission fails?")
    bad = [v for v in rows("implementation-fields") if v["given_but_wrong"] == "1"]
    look = {(v["id"], v["arm"]) for v in bad}
    assert (
        len(bad) == 14
        and len(look) == 6
        and all(v["observed"] == "" for v in rows("decisions") if (v["id"], v["arm"]) in look)
    )
    b.para(
        "Fourteen correct new claims appeared on failed field evaluations. All came from six expiry submissions in which the grader obtained no classifiable value on any field. We observed no case of code choosing the other allowed value against an explicit current proposal."
    )
    b.note(
        "A surviving proposal is a risk marker. No later worker saw these particular lists under experimental control. Removing text from a proposal list may also indicate confirmation. We cannot infer deletion or a change to the entire store."
    )


def audit(b):
    b.page(
        "ic_review",
        "Appendix   /   Reading the release audit",
        "The rule, its source and its location",
    )
    b.lead(
        "One assessor reviewed 974 new proposals across 480 releases. The review was retrospective. We knew how many jobs passed and which client wrote more often before reading the proposals systematically."
    )
    summ = data("implementation-results")
    grid = []
    for key, label in (
        ("archive-full", "Full   /   Archive"),
        ("current-full", "Full   /   Current"),
        ("old-full", "Full   /   July"),
        ("archive-expired", "Expiry   /   Archive"),
        ("current-expired", "Expiry   /   Current"),
        ("old-expired", "Expiry   /   July"),
    ):
        j = summ["jobs"][key]
        v = summ["fields"][key]
        grid.append(
            [label, j["n"], j["wrote"], j["proposals"], v["added"], v["incomplete"], v["old_again"]]
        )
    assert sum(r[2] for r in grid) == 227 and sum(r[3] for r in grid) == 974
    b.grid(
        ["Start", "Jobs", "Wrote", "Notes", "Current", "Partial", "Old again"],
        grid,
        [134, 45, 51, 55, 65, 62, 70],
        highlight=(1, 4),
    )
    b.caption(
        "New text only.",
        "Wrote counts jobs, Notes counts new proposals. The last three columns count fields, at most six per job. Current means at least one complete new rule, Partial at least one incomplete statement and Old again a complete new restatement of the obsolete choice. The categories can overlap.",
    )
    b.para(
        "With current summaries already present, workers added 409 proposals. They restated 361 rules, 243 with complete archives and 118 after expiry. Of 128 fields whose source had expired, 39 received a new current explanation. A repetition could add an attachment that helps later retrieval."
    )
    b.head("What counted as a claim")
    b.para(
        "We set aside unchanged background records and exactly matching seeded text. Counting distinct new strings once within a session gives 969. The same text can have different selections. We retained those differences. Cards showed six current decisions, earlier alternatives, text and selections, with client, condition, job and grade masked. Wording could reveal the condition."
    )
    b.para(
        "A complete rule needs the input mapping, multiplier, offset, prefix and width, rounding unit and direction, or threshold with inclusion, as appropriate. A list of outputs alone can be partial. A reference to an approval alone supplies no conversion. Explicitly disclaimed placeholders receive no full credit."
    )
    b.para(
        "Ticket text requires the exact current identifier. A source link requires a resolved selection on the approval path. Schema coverage uses the recorded range over the matching line. The compact export lacks the whole-file flag. We checked Python ranges against submitted code."
    )
    b.note(
        "The evidence archive includes the masked cards, every label, a field ledger, separate counts by client and a script to recompute the review. No independent assessor repeated this reading."
    )


def commands(b):
    b.page(
        "ic_tools", "Appendix   /   Commands after a revision", "When a new link leaves two answers"
    )
    b.lead(
        "In 28 jobs with all approvals searchable, a worker added proposals using only plain links. All 28 left three obsolete instructions. Twenty-seven added current guidance that contradicted at least one of them."
    )
    ledger = rows("revision-summary")
    groups = []
    for expired, mode, name in [
        (0, "none", "No new proposal"),
        (0, "link", "Ordinary link"),
        (0, "replace", "Link with replacement"),
        (0, "update", "Update"),
        (1, "none", "No new proposal"),
        (1, "link", "Ordinary link"),
        (1, "update", "Update"),
    ]:
        batch = [v for v in ledger if int(v["lapse"]) == expired and v["mode"] == mode]
        groups.append(
            ["Expiry" if expired else "Full", name, len(batch)]
            + [
                sum(int(v[k]) for v in batch)
                for k in ("unresolved", "conflicting", "clean", "clean_set")
            ]
        )
    assert [g[2:] for g in groups] == [
        [25, 75, 0, 0, 0],
        [28, 84, 61, 0, 0],
        [4, 0, 0, 9, 2],
        [7, 0, 0, 21, 7],
        [15, 45, 0, 0, 0],
        [16, 48, 24, 0, 0],
        [1, 1, 0, 2, 0],
    ]
    b.grid(
        ["Archive", "Recorded action", "Jobs", "Old", "Both", "Clean", "All three"],
        groups,
        [65, 146, 49, 49, 49, 54, 70],
        align="llrrrrr",
        highlight=(1, 5),
        dy=19,
    )
    b.caption(
        "All 96 starts with July proposals.",
        "Old, Both and Clean count changed fields. All three counts jobs with complete unopposed replacements on all three changes. Update and replacement rows include one job each that also added ordinary links. No expiry session used link with replacement.",
    )
    b.head("What the client returned")
    b.para(
        "After examining the claims we matched 276 new proposals by identifier to 173 tool returns. The client acknowledged 229 additions by plain link, 21 by link --replaces and 26 by update. The latter two counts together matched the 47 missing original texts, including 12 for unchanged choices. The check holds within every job."
    )
    b.para(
        "All four jobs using replacement links were Astra sessions. Two left all three revisions complete. One omitted the equality case for a threshold. One listed two sets of output codes without their inputs. All eight sessions using update ran Opus. The one with expiry corrected both retrievable revisions."
    )
    b.head("Why this does not rank the commands")
    b.para(
        "Agents chose whether to write, what to say and how to record it. Opus also encountered denials of calls containing an update, a replacement link and a help request in three separate jobs. No new proposal appeared in those jobs. We cannot know which commands would have succeeded with different permissions."
    )
    b.note(
        "The pattern suggests a practical test. When adding instructions to existing work, show the author the older claim and ask whether the two should coexist. Measure later mistakes, false retirements and review cost before adopting that workflow."
    )
