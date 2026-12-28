"""Check developer reports with historical source and execution."""

import json

from .layout import DATA, data, link
from .questions import discussion, witness


def from_case(task, doc, tag, text):
    rec = next(
        r
        for r in map(json.loads, (DATA / "intent-sources.jsonl").read_text().splitlines())
        if r["task"].endswith("-" + str(task))
    )
    r = rec["documents"][doc]
    return link(
        f"https://github.com/{tag}/blob/{r['commit']}/{r['file']}#L{r['first']}-L{r['last']}", text
    )


def event(n, text):
    r = next(
        r
        for r in map(json.loads, (DATA / "intent-frame.jsonl").read_text().splitlines())
        if r["event"] == n
    )
    return link(r["url"], text)


def conversion(b):
    b.page("ratio", "Appendix   /   Checking a report", "The integer that looked redundant")
    b.lead(
        f"A SymPy developer {event(25931, 'described introducing a bug')} after missing the purpose of an integer conversion. The conversion was still visible. We asked when omitting it could actually break a test."
    )

    def cite(i, text):
        return from_case(14031, i, "sympy/sympy", text)

    b.para(
        f"The {cite(2, 'older code')} converted one exponent to an integer. A new path raised a generator to a ratio of two exponents without converting the ratio. A {cite(4, 'later repair')} converted that ratio as well as extending the code to handle a wider range of inputs."
    )
    b.para(
        f"We took the {cite(5, 'new integral test')} back to the opening version, then added only that conversion. We ran the same test after the repair, then removed just the conversion from the repaired program. Each ran with a Python and a GMP integer backend."
    )
    obs = list(map(json.loads, (DATA / "intent-cases.jsonl").read_text().splitlines()))
    table = []
    for name, phase, t in [
        ("Opening", "base", 0),
        ("Opening, add conversion", "base", 1),
        ("After repair", "end", 0),
        ("After repair, omit conversion", "end", 1),
    ]:
        row = [name]
        for kind in ("python", "gmpy"):
            answers = [
                r["result"]["result"]
                for r in obs
                if r["phase"] == phase
                and r["backend"] == kind
                and r["toggle"] == t
                and not r["trace"]
            ]
            assert len(answers) == 2 and len(set(answers)) == 1
            row.append(answers[0])
        table.append(row)
    b.grid(
        ["Program", "Python integers", "GMP integers"],
        table,
        [218, 135, 129],
        dy=24,
        highlight=(3,),
    )
    b.caption(
        "An earlier failure hid a later one.",
        "Both opening variants failed before a successful result. A test on the repaired version separated the backend-specific effect of omitting the conversion. Each verdict repeated in a clean process.",
    )
    b.head("Where the type mattered")
    b.para(
        f"We traced calls into the {cite(6, 'GMP greatest common divisor routine')}. With the repair it received GMP integers throughout. Removing the conversion sent one pair of SymPy integers into the routine. It raised TypeError there. The same omission still passed with Python integers."
    )
    b.para(
        "A useful handoff would name the backend, the input and the conversion to retain when introducing a parallel path. A search for the existing operation could show what the older method did without explaining the failure mode."
    )
    b.note(
        "CPython 3.9.25, gmpy2 2.1.5 and mpmath 1.3.0. These later packages need not reproduce the original environment. Tracing left the verdicts unchanged. Counts can vary. The two repaired GMP runs made 1,138 and 1,166 traced calls."
    )


def decisions(b):
    b.page("reconsider", "Appendix   /   Checking a report", "What if the old reason was right?")
    b.lead(
        "Remembering an earlier reason can preserve a decision, reverse it or leave a reviewer uncertain. We followed three discussions with different outcomes."
    )
    b.head("attrs   /   Keep an inherited guarantee")
    b.para(
        f"A {event(20153, 'change of direction')} cited an earlier decision about frozen classes. The {from_case(663, 3, 'python-attrs/attrs', 'opening test')} said that subclasses inherit this property. It instantiated a subclass and read its fields. We took the extra step of assigning to the inherited field and the new field. Both assignments failed with the expected exception before and after the integration."
    )
    b.para(
        "We retained the illustration but excluded it from the strict question count. The author reported a discovery and questioned the merits. Earlier uncertainty about what the project intended was only implicit."
    )
    b.head("Click   /   Reverse the decision")
    b.para(
        f"A contributor {event(11200, 'identified an earlier review')} and disputed its rationale. The {from_case(1803, 0, 'pallets/click', 'earlier progress bar')} used a half-second threshold. We simulated an interactive terminal with a stationary clock and iterated over four entries. Before the change there was no initial output and no completion percentage. Afterward we saw zero percent at entry and 100 percent at completion."
    )
    b.para(
        "A memory that merely ordered a future maintainer to suppress short operations could work against that change. A useful record would distinguish why a delay had been introduced from the current requirement."
    )
    b.head("lintr   /   Keep the doubt")
    b.para(
        f"A {event(9300, 'search of the original review')} found earlier evidence about a test. A {event(9318, 'later comment')} still left its purpose in doubt. We traced the {from_case(928, 0, 'r-lib/lintr', 'original line')} to the opening tree and the parent of integration. The {from_case(928, 3, 'r-lib/lintr', 'merged test')} kept a negative check with another linter and another input. Recovering the line did not resolve the intent."
    )
    b.note(
        "We selected these examples and the conversion case after reading their discussions. For the three Python projects we checked the revisions and ran paired tests twice. For lintr we inspected the actual sources and attribution. We had no R interpreter available and report no execution result."
    )


def sign(b):
    v = data("passage-results")["134"]
    assert not v["changed"]
    b.page(
        "negative-factor",
        "Appendix   /   Checking a report",
        "A convincing explanation loses credit",
    )
    b.lead(
        f"A {discussion(134, 'discussion in SymPy')} suggested that allowing a minus sign to be extracted freely would stop a function from distinguishing an expression from its negative."
    )
    b.para(
        f"The first search seemed to support this. The {witness(134, 'sympy/core/expr.py:2133-2172', 'decision routine')} tries both signs. When those trials differ it can immediately choose. In a closer reading we noticed a fallback when the two results tie. We withdrew credit for a demonstrated dependency."
    )
    b.head("Make the suspected cause happen")
    b.para(
        "We changed only extraction of a factor of minus one in the version available before the question. The operation now always returned the negated expression. We tried 14 expressions, including products, sums and quotients, each with both signs. We checked the intermediate and final decisions separately."
    )
    table = []
    for name, key in [("Original", "before"), ("Always extract", "after")]:
        r = v[key]
        table.append(
            [
                name,
                f"{r['successes']} / 28",
                f"{r['different_extraction']} / 14",
                f"{r['different_result']} / 14",
            ]
        )
    b.grid(
        ["Program", "Extractions", "Split at first test", "Split at end"],
        table,
        [144, 91, 137, 110],
        dy=27,
        highlight=(1,),
    )
    b.caption(
        "Split means the signs received different decisions.",
        "The intervention eliminated all 11 initial distinctions. The function still distinguished both signs of every pair. No final choice changed. These 14 examples do not prove equivalence for every possible expression.",
    )
    b.para(
        "For the product x times y, the original function declined to extract the sign from the positive product and accepted it from the negative product. It made exactly those final choices again after the intervention."
    )
    b.head("What belongs in a record?")
    b.para(
        "A defensible note can say that a change disables the first test and that sign symmetry must be checked. The stronger prediction that the function will fail is unsupported here. Preserving a confident causal explanation after seeing only the first branch would perpetuate a mistake."
    )
    b.note(
        "This is question 134. We froze the narrower reading before this executable check. It is the one withdrawal between the 32 preliminary credits and the directed investigation. We keep both judgments and their supporting passages."
    )


def solver(b):
    x = data("passage-results")
    assert x["193"]["solved"] == [2, 0] and x["160"]["repaired"] == "1 + sqrt(3)*I"
    b.page(
        "reply-experiment", "Appendix   /   Checking a report", "A test that cannot explain itself"
    )
    b.lead(
        f"A SymPy {discussion(193, 'reply')} identified two working examples that depended on a particular rewrite. Their tests specified results. They did not require a solver to take any particular route."
    )
    b.para(
        f"We took the {witness(193, 'sympy/solvers/solvers.py:2750-2753', 'three-line rewrite')} that tried exponentials, removed just those lines from the earlier source and ran the original {witness(193, 'sympy/solvers/tests/test_solvers.py:1748-1751', 'first')} and {witness(193, 'sympy/solvers/tests/test_solvers.py:1976-1978', 'second')} examples. We checked a simple linear equation alongside them."
    )
    b.grid(
        ["Equation or test", "Earlier source", "Without rewrite"],
        [
            ["Exponential powers", "Pass", "NotImplementedError"],
            ["sin(x) + tan(x) = 0", "Pass", "NotImplementedError"],
            ["3x − 6 = 0", "Pass", "Pass"],
        ],
        [173, 116, 193],
        dy=24,
        highlight=(1,),
    )
    b.caption(
        "Question 193.",
        "The two failures reproduce the specific dependence reported in the reply. We kept the historical reading at partial support. The new experiment was unavailable at the cutoff.",
    )
    b.head("A second prediction changes a number")
    b.para(
        f"A {discussion(160, 'discussion of nested radicals')} concerned whether the imaginary unit should count as a square root. The earlier code assigned depth zero to both i and 4 + i. We changed the rule for i alone, giving both expressions depth one."
    )
    b.para(
        "For the square root of −2 + 2i√3, the unmodified program gave 1 − √3. Squaring this real value cannot produce the complex input. The single change gave 1 + i√3. Its square matched the input and it had the intended sign. The integrated code agreed."
    )
    b.para(
        "An earlier note could record a known discriminating input. These tests qualify two reported claims about behavior. They cannot establish an author’s motive or whether a knowledgeable agent would have performed the same experiments independently."
    )
    b.note(
        "These six follow-ups used CPython 3.9.25 and, for SymPy, mpmath 1.3.0 and Python integers. We repeated each intervention in a clean, restricted process. The public source identifiers, tests, scripts, input hashes and paired outputs are in the review archive."
    )


def witness_cases(b):
    x = data("passage-results")
    assert x["178"]["wrong_accepted"] == [6, 0] and x["169"]["same_matrix"]
    b.page(
        "test-cannot-tell",
        "Appendix   /   Checking a report",
        "Checks that could miss the difference",
    )
    b.lead(
        "The remaining three examples concern a field a copy operation could miss, a path a numerical answer could hide and six assertions that accepted wrong values."
    )
    b.head("Question 108   /   A replacement leaves a gap")
    b.para(
        f"In attrs a {discussion(108, 'question about a deprecated function')} led to a {witness(108, 'W330309215:3-9', 'discussion in another project')}. Could the replacement do everything the old function did? We defined an object with a field y of value two, excluded from initialization. We asked each function to create a copy with y set to seven."
    )
    b.para(
        f"The {witness(108, 'src/attr/_funcs.py:329-350', 'older function assoc')} succeeded, leaving the original unchanged. The {witness(108, 'src/attr/_funcs.py:362-379', 'replacement evolve')} raised TypeError. The warning predicted removal even as the docstring ruled it out. After integration the warning disappeared, with the same split in capability."
    )
    b.head("Question 169   /   An indirect path")
    b.para(
        f"A {discussion(169, 'proposal in SymPy')} concerned the distinction between direct connections and cached transforms. We built four reference frames in a chain. Computing the transform from D to A added a cached entry. The {witness(169, 'sympy/physics/vector/frame.py:518-529', 'graph of direct connections')} still described three steps."
    )
    b.para(
        "When we let every cached entry count as a direct connection, the computed path shortened to one step. The matrix was unchanged. The later cache test passed on both unmodified versions. This example supports the distinction between the two data structures without demonstrating a numerical failure."
    )
    b.head("Question 178   /   Six false positives")
    b.para(
        f"Several {witness(178, 'sympy/combinatorics/tests/test_subsets.py:7-11', 'old checks')} relied on inherited equality. The {witness(178, 'sympy/combinatorics/subsets.py:55-65', 'subset constructor')} kept state outside the arguments that equality examined. Even different subsets compared equal, as a {discussion(178, 'reply')} noted."
    )
    b.para(
        "We replaced the expected subset with a deliberately wrong empty one. All six equality checks still succeeded. After the repair all six rejected the substitution. The original comparisons passed in both versions. A test is useful evidence about a future decision only if it distinguishes the alternatives."
    )
    b.note(
        "These cases were chosen to explain different kinds of evidence. The number of examples demonstrating a failure cannot estimate a rate in the 76 requests."
    )
