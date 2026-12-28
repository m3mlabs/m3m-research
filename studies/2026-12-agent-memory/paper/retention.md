# What should travel with an old issue?

The [four-way study](unmarked.md) asks how much a note adds with the original discussion present or absent. A team deciding what to carry across a service boundary can also have a choice between preserving the whole discussion and writing a summary. These are two different decisions. Preserving the source can be relatively cheap, and a writer can change what a future reader sees as well as which details survive.

We have the previous experiments, the schedule and the ages of the comments. The new reader study is running. We have inspected none of its grades, discussion returns or patches. This diagnostic uses its exact same assignments, without new inference, a new primary comparison or any change in selection or stopping. It can illustrate the consequences of particular policies on these tasks. It cannot identify a frequency of private information loss.

## Carrying the discussion versus summarizing it

Directly compare the `preserved` reader with `available`, charging the one-use triage author to the former, even if it abstained. The shared starting materials include the request, the earlier archive and an ordinary checkout. The former has only the linked note if one was made. The latter has the complete discussion as a searchable file. No instruction points to the discussion file. The intervention changes content and route together. Give the primary-grade paired difference, gains and losses, a descriptive 95% interval, the earlier bounded sensitivity, equal-project comparison and the requirement for two passes. Compare actual delivery before editing, separate from the offer. Keep the [localized study](triage.md) apart. There the discussion or note was put directly in the request.

## If the handoff boundary depends on age

Use the time from the last available comment or edit to the pull request opening. In this frame 55 of 114 histories had at least a day of inactivity, 40 at least seven days, 27 at least 30 days and 19 at least 90 days. Define six scenarios from these cutoffs plus every issue crossing the boundary and none doing so. In each scenario the discussion still accompanies the other issues automatically. Apply the four transfer policies only to issues meeting the cutoff.

| Policy at the boundary | Study response | Extra work |
| --- | --- | --- |
| Carry neither | `absent` | None |
| Keep the raw discussion | `available` | Store the discussion file |
| Keep a linked handoff | `preserved` | Ask the writer, retain its answer if any |
| Keep both | `linked` | Store the file and ask the same writer |

Calculate gains and losses with the entire 114 as denominator. Show how many issues, projects, nonempty notes and reference tokens are involved. A measure of visible text length uses the original Qwen tokenizer on the discussion and memo. It excludes the service index and the number of times the text was read. Charge reader and author inference by the six existing scenarios. No item incurs a writer cost unless its policy asks for the handoff. Omit telemetry from outcomes and any assumed cost of storage. Distinguish an unavailable reader cost from zero cost. Report extrema on all pairwise differences for missing or unresolved grades, cancelling identical reader assignments before allowing either result.

The split is a scenario at the handoff, with the triage worker able to see the original evidence up to that point and the next worker in a different session. No earlier worker is assumed to know the time of the last comment or the future request. We do not backdate any note, simulate a real deletion, evaluate the legality of retaining deleted information or assume that a new comment would leave a summary intact. An old thread can be more or less consequential than a recent one.

## Dependence on which cases go missing

A percentage of discussions becoming unavailable does not identify a return on writing. Suppose the team commissions a handoff on every issue. For each issue compute its paired grade change with the raw file retained, then the corresponding change with the file absent. With exactly `k` local files absent, the gain across all jobs starts at the sum of changes with all files present. Add the difference of the two changes for each of the `k` affected issues.

For every `k` from zero through 114, compare a uniformly sampled set of that size in expectation, the actual age order with issue ID as a tie break, and the smallest and largest totals obtainable by assigning unavailability to particular issues. Extremes come from sorting those within-issue differences. Use the first grades and repeat with the requirement for two passes. Check the extremes with a separate enumeration by dynamic programming. Show the same calculation with writer work restricted to the affected issues, so the jobs whose sources survive do not incur a handoff. Verify agreement at the calendar cutoffs. With incomplete responses omit these curves and retain the full scheduling bounds above.

This is a sensitivity analysis on the recorded responses. The extreme assignments use hindsight, including noise from the particular draws. They supply neither attainable predictions nor confidence limits for the underlying agent. Even the result for uniformly chosen files assumes that other issues do not change what a worker sees. We do not choose a cutoff, tune a policy to this frame or extrapolate to employers from these simulations.
