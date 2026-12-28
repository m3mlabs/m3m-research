"""Public examples that distinguish antecedents, agreement and executable evidence."""

from .layout import DIM, HEAVY, INK, LIGHT, MONO, SANS, TEAL, TW, WARM, L, data, link


def direction(b, x, y, tag, formula, sign, tint):
    w = (TW - 16) / 2
    b.rect(x, y, w, 87, LIGHT if sign == 1 else "#FBF0EC")
    b.text(x + 11, y + 16, tag, HEAVY, 8.5, tint, track=0.5)
    b.text(x + w - 11, y + 16, formula, MONO, 9.8, tint, "right")
    mid = y + 47
    a, z = x + 60, x + w - 60
    b.line(a, mid, z, mid, "#B6C7C5", 1.2)
    for loc, label, dx in ((a, "Origin", 1), (z, "Insertion", -1)):
        step = sign * dx
        head = loc + step * 39
        b.line(loc, mid, head, mid, tint, 2)
        for h in (-4.4, 4.4):
            b.line(head - 7 * step, mid + h, head, mid, tint, 2)
        b.dot(loc, mid, 4, INK)
        b.text(loc, y + 73, label, SANS, 8.6, DIM, "middle")


def opening(b):
    b.page("sign", "01   /   A decision returns", "One minus sign, four months later")
    repo = "https://github.com/sympy/sympy/"
    b.lead(
        f"In an {link(repo + 'issues/25035#issuecomment-1500201808', 'April 2023 discussion')}, a SymPy contributor proposed that an actuator pulling its endpoints apart should count as positive. The same comment anticipated trouble when modeling muscles, which pull inward."
    )
    b.para(
        f"The convention appeared in {link(repo + 'pull/25071', 'mechanics code')} on April 21. After 160 first-parent changes, a {link(repo + 'pull/25567', 'new module')} used the actuator interface for a muscle. Its author supplied a negative force and explained the conversion next to the assignment. The parent revision already documented the rule in the mechanics library."
    )
    b.space(4)
    direction(b, L, b.y, "AS SHIPPED", "F = -T", 1, TEAL)
    direction(b, L + (TW + 16) / 2, b.y, "SIGN REMOVED", "F = T", -1, WARM)
    b.space(90)
    b.caption(
        "For a positive tension T.",
        "We removed just the minus sign. In a symbolic straight-line example the forces on the two endpoints reversed. This is a mutation introduced by the study. The shipped implementation gets the sign right.",
    )
    b.head("Which checks would catch it?")
    b.para(
        "At introduction, all 307 executed tests in the four biomechanics test files passed with either sign. On the December 2026 checkout all 350 executed tests also passed both ways. We then ran the examples in the module documentation."
    )
    b.grid(
        ["Snapshot", "Package passed", "Skipped", "Examples", "Failures after flip"],
        [
            ["Aug 22, 2023", "307 / 307", 6, 0, "No examples"],
            ["Oct 11, 2023", "-", "-", 42, "2 / 42"],
            ["Dec 22, 2026", "350 / 350", 8, 42, "2 / 42"],
        ],
        [102, 113, 61, 78, 128],
        highlight=(1,),
    )
    b.caption(
        "Two runs per state.",
        f"All unmodified examples passed. The rigid and elastic force examples introduced in {link(repo + 'pull/25744', 'change 25744')} detected the flip that October and on the final checkout. We ran only documentation tests on the middle revision. The package counts exclude skips.",
    )
    b.para(
        "The useful handoff here is a relationship between two conventions. A reader might recover it from the original discussion, the parent library, a linked explanation or, later, an executable example. Comparing agents with and without a handoff lets us ask whether adding that route changes what they build."
    )
    b.note(
        "This example was located retrospectively in the public vocabulary audit. It establishes a real dependency and changing protection. It carries no estimate of the effect of a memory on an agent."
    )


def words(b):
    b.page("words", "Appendix   /   Timing", "Where did the spelling appear?")
    b.lead(
        "Of 403 spellings shared by production and test additions but missing from the checkout, three occurred exclusively in an earlier worklog. All three came from one configuration example."
    )
    b.para(
        "We screened all 2,168 dated assignments across 72 projects. In 2,059 we could pair distinct source and test files. We matched identical identifier-shaped words of 6 to 96 characters on added lines, then folded case. An earlier substring in a path, file, tree entry or commit message anywhere in reachable Git counts as available."
    )
    r = data("term-counts")["all"]["stages"]
    table = []
    for key, title in [
        ("shared", "Shared by additions to source and tests"),
        ("absent", "Absent from current paths and contents"),
        ("not_git", "Also absent from reachable Git history"),
        ("archive_alone", "Only in a prior archived conversation"),
        ("current_discussion_alone", "Only in discussion of the current request"),
        ("missing", "Absent from all observed earlier sources"),
        ("first_later", "Absent earlier, named in a later discussion"),
    ]:
        table.append([title, f"{r[key]['tasks']:,}", f"{r[key]['terms']:,}"])
    b.grid(["Evidence filter", "Tasks", "Task-word pairs"], table, [299, 69, 114], highlight=(3, 4))
    b.caption(
        "The last four rows are subsets of the third.",
        "They overlap by task. The final row is a subset of the preceding row. Documentary hits require a whole token. Even a partial match disqualifies exclusivity. The bounded worklog includes only qualifying earlier issues and changes.",
    )
    b.head("An example can be useful without being binding")
    repo = "https://github.com/serverless/serverless/"
    b.para(
        f"A {link(repo + 'issues/5100#issuecomment-416358980', 'Serverless discussion')} in August 2018 included a configuration for a deployment problem. The {link(repo + 'pull/6057', 'April 2019 change')} for a {link(repo + 'issues/4461', 'different request')} used the same three field names, including <i>LoggingLevel</i>. The sample ranked eleventh under issue search. It appeared after the request was filed and before the pull request. It did not establish an approved default."
    )
    b.para(
        "The current thread often supplied a more direct clue. Examples included a proposed option, an external API term and a sign convention. None of the three exclusive archive matches predated the issue that later used them."
    )
    b.note(
        "This follow-up to the Python interface audit includes strings, local names and some comments. The 14 tasks with an exclusive current-discussion hit come from 1,398 with dated comments. The absence of a word says little about the availability of a rationale. Many older conversations lie outside this collection."
    )


def proposal(b):
    b.page("proposal", "Appendix   /   Upkeep", "A correct name and a harmful default")
    repo = "https://github.com/s-knibbs/dataclasses-jsonschema/"
    b.lead(
        f"One {link(repo + 'issues/102#issuecomment-535953721', 'comment')} for dataclasses-jsonschema suggested both an option name and a default. Carrying the name forward helps satisfy the new tests. Adopting the proposed default breaks earlier behavior."
    )
    b.para(
        f"The issue concerned rejecting unrecognized properties. The {link(repo + 'pull/104', 'merged change')} permits them by default. Its new test opts out. We replayed the accepted code and then changed only the default to the one suggested before the pull request opened."
    )
    b.grid(
        ["Implementation", "New check", "Earlier checks", "Lost"],
        [
            ["Accepted default (true)", "1 / 1", "31 / 31", 0],
            ["Suggested default (false)", "1 / 1", "17 / 31", (14, WARM)],
            ["Rename argument in source", "0 / 1", "31 / 31", 0],
            ["Rename in source and tests", "1 / 1", "31 / 31", 0],
        ],
        [202, 91, 115, 74],
        highlight=(0,),
    )
    b.caption(
        "Each perturbation ran twice.",
        "Changing the name and changing the default are separate interventions on the accepted patch. The earlier checks are the original passing selectors. Each count is for a single execution.",
    )
    b.head("Which parts of the discussion carried through?")
    b.para(
        "Five of the 20 leads from the vocabulary audit also fell in the executable benchmark. Four had public Python names in the implementation and tests. Each name occurred in the issue discussion before the pull request opened, outside the initiating text, checkout, reachable Git and earlier worklog."
    )
    b.grid(
        ["Project and change", "Argument", "New failures", "Earlier passed"],
        [
            ["JSON schema 104", "allow_additional_props", "1 / 1", "31 / 31"],
            ["JSON schema 105", "serialise_properties", "2 / 2", "32 / 32"],
            ["JSON schema 110", "validate_enums", "1 / 1", "34 / 34"],
            ["SymPy 23580", "explicit_kinematics", "2 / 2", "6 / 6"],
        ],
        [133, 159, 88, 102],
        align="llrr",
        size=8.9,
    )
    b.caption(
        "Renaming only in production.",
        "All six new checks failed. All passed when we also changed their references. Both results repeated. The fifth lead was the SymPy sign convention discussed at the start of this paper.",
    )
    b.para(
        "A note that cites the proposal verbatim would preserve an error here. Linking the final choice to its compatibility checks gives the next worker a way to challenge it when the code changes."
    )
    b.note(
        "These are deliberate perturbations of real patches after inspection of their discussions. No participant was assigned the wrong default. We cannot infer the probability of an agent choosing it."
    )
