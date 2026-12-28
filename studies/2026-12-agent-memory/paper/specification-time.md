# Was the acceptance condition known in time?

## Why ask this question

The handoff should help someone recover an earlier decision. A benchmark can also ask the worker to anticipate one. In ticket M114 a request for a clearer exception led to a later discussion about accepting arguments in either order. The linked edit produced a helpful error and failed the test. The search edit silently accepted both orders and passed. If this is common, a choice concealed by the benchmark could be a poor target for training a writer.

We have seen the public grades and all previous diagnostic studies, reviewed examples for a separate [question audit](intent-context.md), and read the exchange above. We counted the available selectors and source events. The following retrospective audit uses **all 167 assignments** without regard to a difference in score, to how a reader solved them or to the existence of a note. It has no new participant sessions, never changes a grade and is separate from the [24 behavioral probes](triage-decisions.md). One AI assessor with previous exposure to the tasks is doing the interpretation.

## Select an obligation independently of outcomes

Take one designated failing test per assignment. Some jobs have many near-duplicate parameterized checks. Make the choice by lowest digest among the target identifiers in the frozen [test evidence](test-evidence.jsonl), SHA-256 of assignment ID, null byte and exact selector. Use the original P requirement of a fail before the repair and a pass with the accepted production change. Each assignment contributes one observation. A passing selector can leave the rest of a job failing.

To locate the obligation, execute the original test files with the evaluator patch in place on the opening code in the same restricted process. Capture the failed assertion or exception position. Match the new outcomes to the sealed successful control. Retain discrepancies, including a failure to reproduce, and any changes elsewhere in the file. Without a trace, use a specific check that can still be identified from the test and mark the weaker basis. Inspect the test itself. Record the narrowest observable behavior needed at the first failure in the selected example, with a source location. Include the relevant input class and distinguishing output, rejection or required warning. For an unexpected exception before a comparison, use the nearest intended behavior tested by the example. Avoid requiring an incidental constant in place of a general instruction that clearly entails the example. Keep exact spelling or exception type where it distinguishes actions. Do not invent a requirement about the implementation.

For this first reading hide participant results and the current issue and pull request discussion. Retain all case descriptions before comparing to the discussion. Mark nonfunctional tests, uncertain claims and cases with no identifiable obligation. Use a fixed order by digest of `specify|ID`. Rereading a case can reveal its history despite masking.

## Check the available language

Use the 1,557 dated events in [the same source pool](intent.md). Inspect the full issue body, discussion before opening, and preserved pull request and issue material from opening through integration, separately. Use the first two phases before the third. The test, source code, patch, title and an external resource merely named in a message do not count as a statement in these bodies. Include inline examples and a sentence endorsing an earlier explicit choice with its contextual reference. Include a proposal even when it lacks final approval. Credit the combined early language when the two parts supply complementary details. Keep event and line references. Divide by the timestamp of the retained version. A late edit can conceal an earlier mention. Do not infer when the team first knew something from this timestamp.

Classify each phase for each obligation.

* **D** specifies the tested behavior for the case. An example or instruction sufficient to infer it uniquely also qualifies.
* **P** gives a clue, partial specification, analogue or request to change the behavior that leaves a material choice open.
* **N** has no such direction. A report that merely shows the failing behavior can earn P if it constrains the desired behavior.
* **X** describes only a competing course that would fail on this case. A course can still be reasonable at that point.
* **B** gives both direct support and a competing proposal.
* **U** cannot be judged, including an unresolved test obligation. Preserve any phase with no events as N for a known obligation.

Reserve a separate **decision in review** flag for affirmative evidence that the parties actively considered alternatives in the retained late material, then explicitly selected the tested behavior. A bare patch, new example, release summary, approval or failure to find an earlier statement is insufficient. Give references for the competing course and the later selection. Mark the narrower subset where the explicit choice departs from an earlier proposed course. Keep first mention in the extract, date of the decision, and authority distinct. Cite any late counterevidence. Do not impute access to an external channel, a person's original intent or the absence of a supporting precedent elsewhere in a repository.

## Repeat and interpret

Retain the initial ratings. Repeat all cases marked as decisions or direct conflict with the early language, plus 40 of the others by lowest digest of `specimen|ID`. Show the same obligations with the labels hidden, ordering by digest of `again-spec|ID`. Also inspect whether a narrower interpretation could change direct credit. Count agreements, show both readings and flag important differences. Keep the single-reader limitation explicit.

Tabulate support in the opening request, before opening and after, plus direct late support missing from the early language. Give the numbers with any later discussion outside the pull request description. Separate an observed decision from later documentation and from a requirement seen only in tests. Report project counts, omissions, the 114 with earlier comments and the 53 without. Include all denominators, even when no late discussion survives. Compare the same selected test and whole-job grades on the Opus localized repairs, triage and searchable tickets by early support and by newly seen direct support. Preserve missing submissions, disputed runs and identical-input reuse. The comparison is descriptive. These groups were selected with access to earlier results. A held-out test is a useful measure of agreement with later code, including when a requirement first appears later. It cannot tell us whether the worker should have known the rule or whether any note would have prevented the error.
