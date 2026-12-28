"""A visual key to interventions on the writer, the inherited state and the reader."""

from .layout import DIM, HEAVY, INK, LIGHT, LINE, SANS, TEAL, WHITE, L, R, data


def branch(b, head, left, above, below):
    b.head(head)
    y = b.y
    h, step, margin = 36, 46, 8
    b.rect(L, y + step / 2, 123, h, INK)
    for j, phrase in enumerate(left):
        b.text(
            L + 123 / 2,
            y + step / 2 + 15 + 12 * j,
            phrase,
            HEAVY if not j else SANS,
            8.8,
            WHITE,
            "middle",
            limit=115,
        )
    b.line(L + 123, y + (step + h) / 2, L + 133, y + (step + h) / 2, INK, 0.95)
    b.line(L + 133, y + h / 2, L + 133, y + step + h / 2, INK, 0.95)
    for i, row in enumerate((above, below)):
        cy = y + step * i
        last = L + 133
        for j, (x, w, prompts) in enumerate(zip([L + 145, L + 313, R - 63], [151, 89, 63], row)):
            b.line(last, cy + h / 2, x - 2, cy + h / 2, INK, 0.95)
            for d in [-1, 1]:
                b.line(x - 5, cy + h / 2 + d * 2.2, x - 2, cy + h / 2, INK, 0.95)
            last = x + w
            fill = TEAL if j == 0 else LIGHT if j == 2 else "#EFF3F4"
            b.rect(x, cy, w, h, fill)
            for k, s in enumerate(prompts):
                f = HEAVY if not k else SANS
                ink = WHITE if fill == TEAL else DIM if k else INK
                b.text(
                    x + w / 2,
                    cy + 15 + 12 * k,
                    s,
                    f,
                    9 if not k else 8.5,
                    ink,
                    "middle",
                    limit=w - margin,
                )
    b.space(h + step + 6)


def split(b):
    assert data("merge-results")["all"]["wins"] == 10
    b.page(
        "where-change", "02   /   Reading the comparisons", "Where does the experiment intervene?"
    )
    b.lead(
        "We can change the earlier assignment or change what survives it. These comparisons answer different questions even on the same 64 customer histories."
    )
    b.text(L, b.y + 9, "READ FROM LEFT TO RIGHT", HEAVY, 8.25, DIM, track=0.65)
    b.rect(R - 218, b.y + 1, 10, 9, TEAL)
    b.text(R - 202, b.y + 9, "Teal marks the assigned difference", SANS, 9, TEAL)
    b.space(21)
    b.line(L, b.y, R, b.y, LINE)
    b.space(7)
    branch(
        b,
        "1   Ask the first worker to hand off the rules",
        ("Full archive", "Common intake job"),
        (
            ("Routine intake", "Pass the same 101 checks"),
            ("Store alone", "New branch"),
            ("0 of 64", "passed"),
        ),
        (
            ("Hand off via m3m", "Pass the same 101 checks"),
            ("Store alone", "New branch"),
            ("48 of 64", "passed"),
        ),
    )
    b.caption(
        "Two writer sessions per history.",
        "Each writer could use m3m. The second instruction added responsibility and named the tool. All readers could search the reduced archive. The code and ordinary files created during intake stayed behind.",
    )
    branch(
        b,
        "2   Give both readers the same ordinary files",
        ("One writer", "Chooses a medium"),
        (
            ("Same handoff files", "With background records"),
            ("New reader", "Same task"),
            ("49 of 64", "passed"),
        ),
        (
            ("Same handoff files", "With writer’s store"),
            ("New reader", "Same task"),
            ("59 of 64", "passed"),
        ),
    )
    b.caption(
        "One additional writer per history.",
        "Both readers inherited the handoff files the writer chose to leave. Only one received its resulting store, including any obsolete records it kept. All ten gains came from the fifteen histories where the writer left no additional file.",
    )
    b.para(
        "All workers in these two comparisons used Opus in Claude Code. Each count requires a correct program for all six customer decisions. A separate check asked which incorrect programs a team’s ordinary tests might still accept."
    )
    b.head("Why it matters who sees a record")
    b.para(
        "During a release, a reader can find a rule in a file, receive it with a search result or read, or ask for a linked record. A worker who doubts a rule might use all three routes. Another who knows the answer might skip every one."
    )
    b.para(
        "We compare all assigned readers, even those who saw nothing. We then use the tool log and submitted code to explain individual gains and losses. Comparing only readers who chose to look up a rule would select on the very behavior the intervention could change."
    )
    b.note(
        "The two comparisons also change the writer’s instruction and what travels between branches. Subtracting one gain from the other would mix these changes. Neither gain isolates the effect of opening a particular record."
    )
