"""Translate the measured contrasts into an example of a future field design."""

from .layout import rows


def limits(b):
    b.page("limits", "16   /   Implications", "Which results would travel?")
    b.lead(
        "The controlled jobs give us a fact that really disappears. The public projects show us what a handoff adds to a testable repair. Neither tells us how often an organization loses a consequential decision."
    )
    b.head("A clean contrast can exaggerate the opportunity")
    b.para(
        "The customer rules were random, the expiry policy removed both old and new approvals for one channel, a summary was allowed, and no owner answered questions. Teams often have partial records, live colleagues or other ways to recover. Some cannot keep a summary when a source expires. We supplied accurate, current statements for the first comparison. Any of those differences could shrink the benefit."
    )
    b.para(
        "The opposite ceiling also matters. The archive was large enough to require selection but the customer registry was consistent. Every full-archive worker succeeded. A broken identifier, conflicting authorities or access through several tools could make ordinary search more difficult."
    )
    b.head("Public evidence misses private decisions by design")
    b.para(
        "We started from merged changes with reconstructable histories. A missing decision that prevented a merge can disappear from this population entirely. Conversations outside the public record cannot be labeled from these archives. Grading favored work with reproducible tests, omitting the cases where a person may be most necessary to evaluate the choice."
    )
    b.para(
        "Most real repair tasks came from a few Python projects. Historical issues and fixes may already be familiar to a model. A restricted Git view does not erase that knowledge. Our native public workers could search but could not run project code. Giving them execution would change the experiment. A comparison across clients also changes the tools and instructions."
    )
    b.head("A stronger test of loss across tools")
    b.para(
        "Eon describes a simulator that advances or rewinds linked enterprise systems [15]. We did not use it. A useful replication would fork the same support negotiation before a handoff. One branch keeps the transcript. A second keeps only an approved exception. A third revokes the exception and records the change under a new account name."
    )
    b.para(
        "In each branch, vary the additional record and let a different agent update the integration. Require the same executable acceptance rule for every copy of that branch. Keep identity resolution, source permissions and a route to the owner visible in the data."
    )
    b.note(
        "This would test a mechanism under richer conditions. A vendor simulation still cannot supply the frequency of lost decisions or the value of avoiding a delay for a particular team."
    )


def size(b):
    b.page("future-size", "16   /   Implications", "How small an effect could we see?")
    b.lead(
        "Suppose lost decisions block just two of every hundred jobs. Even perfect preservation can recover at most two percentage points through that route. A costly error on one of those jobs could still justify the work."
    )
    b.para(
        "The precision needed depends on how often the two sessions disagree. If 6% of jobs improve and 4% regress, the net gain is two points with 10% disagreement. At 11% improving and 9% regressing the same gain is harder to detect."
    )
    b.head("How many pairs would a new test take?")
    sizes = [500, 1000, 3000, 10000]
    tests = {
        (int(v["pairs"]), int(v["discordance_pct"]), int(v["gain_points"])): float(v["reject"])
        for v in rows("future-precision")
    }

    def power(n, q, d):
        x = tests[n, q, d]
        return ">99.9%" if x > 0.999 else f"{100 * x:.1f}%"

    b.grid(
        ["Net gain", "Disagree", *[f"{i:,} pairs" for i in sizes]],
        [
            [f"{d} " + ("point" if d == 1 else "points"), f"{q}%", *[power(i, q, d) for i in sizes]]
            for q, d in [(10, 1), (5, 2), (10, 2), (20, 2), (10, 5)]
        ],
        [79, 67, 84, 84, 84, 84],
        highlight=(2,),
        dy=19.2,
    )
    b.caption(
        "Hypothetical power.",
        "One two-sided paired binary test at 5%. Disagree is the chance that exactly one of two fresh sessions passes. These examples played no role in stopping collection.",
    )
    b.para(
        "Assume independent, identically distributed pairs. With disagreement probability <i>q</i> and net gain <i>d</i>, the number of disagreements is binomial. Each favors the handoff with probability (<i>q</i> + <i>d</i>) / (2<i>q</i>). We sum the probability of falling in either exact 2.5% tail of a fair coin test over all possible counts of disagreements."
    )
    b.para(
        "At 10% disagreement a two-point gain is detectable in 25% of studies with 500 pairs and 93% with 3,000. A one-point gain takes even more data."
    )
    b.head("Estimate frequency and consequences separately")
    b.para(
        "Draw a consecutive sample of jobs across teams. Include jobs that generated no record. For each, have the owner identify any prior decision that changed acceptance and the ordinary sources a new worker could access. Check those sources at the date of the assignment. Keep unknowns separate. This gives the denominator that a curated set of handoffs lacks."
    )
    b.para(
        "Then sample more heavily where loss is plausible. Compare ordinary search with and without a maintained record in isolated copies, keeping the sampling probabilities. Count regressions, interventions by the owner, cost and serious errors. Weight back to the original workload. A separate analysis can value rare errors by severity."
    )
    b.note(
        "These power numbers would need recalculation for a weighted or clustered study. Several jobs in one repository can share a decision, a reader or a grading mistake. Repeating one job cannot supply new organizations."
    )
