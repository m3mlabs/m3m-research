"""A strict handoff screen and a deliberately more permissive point-level audit."""

from .layout import HEAVY, INK, LIGHT, MONO, TEAL, TW, WARM, L, data, link, rows


def naming(b):
    b.page("collision", "Public history   /   A worked example", "The price of one underscore")
    gh = "https://github.com/s-knibbs/dataclasses-jsonschema/"
    b.lead(
        "A Python serializer needs somewhere to store the name of a type tag. "
        "Why give that internal attribute two leading underscores? "
        "A decision made five days before the change explains the risk."
    )
    b.para(
        f"On 1 July 2019, a contributor requested {link(gh + 'issues/69', 'support for type tags')}. "
        f"While that issue was open, a different user asked to use {link(gh + 'issues/83', 'a field called _id')}. "
        f"The {link(gh + 'pull/86', '5 August fix')} moved internal cache names out of the way of fields with one underscore. "
        "Two underscores at the start of a class attribute trigger Python’s name mangling."
    )
    b.para(
        f"On 10 August the {link(gh + 'pull/92', 'type-tag implementation')} used that pattern for a new purpose. "
        "The file already showed both single and double prefixes. A Qwen4 handoff written from the earlier fix "
        "explained which names users might need and recommended double underscores for new shared state."
    )
    b.head("A program that passes and writes the wrong key")
    b.para(
        "We changed only the storage name throughout the accepted implementation. All 28 checks in "
        "the historical test file still passed. Then we serialized a record of type Conflict that "
        "asks for a tag named kind. Its ordinary user field, _discriminator_name, contains the text user."
    )
    y = b.y
    b.rect(L, y, TW, 93, LIGHT)
    for i, (label, key, col) in enumerate(
        [
            ("Original internal name     __discriminator_name", "kind", TEAL),
            ("One underscore            _discriminator_name", "user", WARM),
        ]
    ):
        at = y + 16 + 43 * i
        b.text(L + 13, at, label, HEAVY, 9.25, col)
        b.text(
            L + 13,
            at + 17,
            '{"_discriminator_name": "user", "' + key + '": "Conflict"}',
            MONO,
            10.7,
            INK,
        )
    b.y = y + 99
    b.caption(
        "Observed dictionaries.",
        "Both variants passed a control with an ordinary field name. A third version with an unrelated "
        "single-underscore internal name passed both probes. We repeated every check from a fresh checkout.",
    )
    b.para(
        "The user value became the key of the type tag. That specific collision explains why adopting "
        "the convention helps. A reviewer could infer it from the cache names or search for the earlier change. "
        "A worker might also choose an unrelated internal name and pass this probe by chance."
    )
    b.para(
        "We counted the naming style as visible in our first audit. On a second pass we credited the "
        "reason as new to the short packet. This judgment matters. Without it, no definite additional "
        "point in that audit reached a reader in a summary."
    )
    b.note(
        "This is a deliberate alteration of real project code. It demonstrates a possible failure. "
        "We do not attribute the altered implementation to the project or a participant."
    )


def quality(b):
    b.page("quality", "Appendix   /   Historical handoffs", "What survived summarization?")
    evidence = data("note-review")
    assert evidence["total"]["n"] == 167
    b.lead(
        "Qwen4 wrote from the earlier fragment alone. We first checked the most consequential claim "
        "against that fragment, then asked how the advice related to the later repair."
    )
    outcome = evidence["total"]["cross"]
    table = []
    for row, title in [
        ("grounded", "Fully supported"),
        ("overreach", "Goes beyond text"),
        ("wrong", "Conflicts with text"),
        ("empty", "Abstained"),
    ]:
        vals = [
            outcome.get(row + "_" + v, 0)
            for v in ("restates", "reconsider", "adjacent", "unrelated")
        ]
        table.append([title] + vals + [sum(vals)])
    b.grid(
        ["Earlier evidence", "Repeats", "Reconsider", "Adjacent", "Unrelated", "Jobs"],
        table + [["Total", 45, 34, 62, 26, 167]],
        [129, 68, 85, 70, 75, 55],
        highlight=(4,),
    )
    b.caption(
        "First assessment.",
        "No note was coded as a clear addition. There were no thin or unresolved cases. Repeats "
        "restates a distinction already visible. Reconsider signals advice the later solution limits or overturns. "
        "Adjacent identifies a related mechanism. Unrelated includes 12 explicit abstentions.",
    )
    b.para(
        "The 167 assignments use 166 earlier sources. A single reused note counted twice. A claim can be "
        "true outside the fragment and still lack support. For example, the writer called a polynomial "
        "multiplication threshold a measured crossover. The source gave the threshold without a benchmark."
    )
    b.para(
        "In 60 jobs the accepted patch changed the line used to select the earlier fragment. Sixteen "
        "of those recommendations needed reconsideration, against 18 of the other 107. Only seven "
        "of the 60 were fully supported by the excerpt. A good location does not certify an explanation."
    )
    b.head("A second chance for a partly useful note")
    check = data("opportunity")
    assert check["source"] == dict(visible=133, none=29, changed=2, incremental=2, open=1)
    assert check["retention"]["visible"] == dict(yes=71, no=40, weak=22)
    b.para(
        "With the notes hidden, we looked for any distinction in each earlier fragment that could "
        "help with the repair or protect nearby behavior. This deliberately generous reading includes "
        "preserving interfaces and calls. We recorded all 167 choices before reopening the notes."
    )
    b.para(
        "We found 133 cases with an already visible point. The memo carried it clearly in 71, "
        "partly in 22 and missed it in 40. In 29 we found no such point. In two we found only a change of rule. "
        "Of two cases with a new detail, one reached the summary. Including the single disputed case "
        "raises this to two of 167. Both counts refer to this particular retrieval and writing policy."
    )
    b.note(
        "One AI assessor made both passes before inspecting reader grades. The second followed the first, "
        "so recognition and reinterpretation are possible. Each judgment, supporting location and message "
        "can be reviewed in the evidence package."
    )


def alternative(b):
    b.page("alternatives", "Appendix   /   Historical handoffs", "Two ways a lead can mislead")
    b.lead(
        "A useful detail can be simple to recover elsewhere. A useful sentence can also sit beside a "
        "bad recommendation. We tested both possibilities on the remaining leads from the second audit."
    )
    mpmath = "https://github.com/mpmath/mpmath/"
    sympy = "https://github.com/sympy/sympy/"
    b.head("One precision setting, three implementations")
    b.para(
        f"An {link(mpmath + 'commit/27eab13de6befea541b6548fe1d978b78508d258', 'old line-ending change')} "
        "showed the slot holding the working precision of an mpmath number. The short packet for "
        f"{link(mpmath + 'pull/847', 'percentage formatting')} lacked the attribute name. The writer abstained. "
        "Yet the earlier file in the full checkout mentioned the attribute on 22 lines."
    )
    b.para(
        "We tested the accepted accessor, a different way to read the context and a fixed 53-bit shortcut. "
        "At 160 bits each of 16 exact inputs differed slightly from one half. The shortcut erased "
        "those differences during scaling. A reader could also use the context directly."
    )
    evidence = rows("detail-checks")
    assert len(evidence) == 8 and all(r["receipt_1"] == r["receipt_2"] for r in evidence)
    b.grid(
        ["Working precision", "Project checks", "53 bits", "160 bits"],
        [
            ["Original nested slot", "4 / 4", "0 / 16", "16 / 16"],
            ["Context attribute", "4 / 4", "0 / 16", "16 / 16"],
            ["Fixed at 53 bits", "4 / 4", "0 / 16", "0 / 16"],
        ],
        [184, 111, 90, 97],
        highlight=(2,),
    )
    b.caption(
        "Agreement with exact percentages.",
        "Inputs were one half plus k divided by 2 to the power 80, for k from 1 to 16. "
        "We compared 30 decimal places using independent decimal and integer calculations. "
        "At 53 bits even the inputs round to one half, so all three versions agree with one another.",
    )
    b.head("A real rationale and an invented restriction")
    b.para(
        f"The {link(sympy + 'commit/3a8f867a6642a269b115b89d623184b4922d1f68', 'older SymPy change')} "
        "assigned bracket placement to the enclosing expression. A later issue showed a custom "
        "infix function missing parentheses after multiplication by a negative number. The note "
        "preserved that responsibility. It also insisted that new classes register in a precedence table."
    )
    b.para(
        f"The {link(sympy + 'pull/27510', 'accepted implementation')} handled a function that supplies its own "
        "precedence. It passed all 14 tests in the selected file. Restricting the new check to registered "
        "names failed one of those tests. The packet itself already suggested the enclosing operation "
        "through a correct positive example. We left the extra value of the rationale open."
    )
    b.note(
        "All eight versions across the three examples had stable outcomes in two executions. "
        "We selected these tests after reviewing the historical changes and before inspecting reader verdicts."
    )
