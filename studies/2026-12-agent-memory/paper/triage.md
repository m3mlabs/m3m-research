# Additional comparison J · Handoffs from issue triage

## Motivation and scope

A spelling audit found cases in which discussion of the current issue contained an important new API choice before a pull request opened. That motivates a different definition of a handoff. A person or agent triages a request and an implementer picks it up in another session. Could a record of that triage improve actual repairs? Could simply delivering the raw thread do as well? This is continuity within one issue, across work sessions. It is a separate claim from reuse across independent requests.

This protocol was written while A and P were running, after the spelling audit, without viewing reader grades. The comparison is supplementary. All earlier registrations take priority, including C. Do not buy any additional inference. Run on the included Claude plan, serially with the other Claude work.

## Enrollment and information

Take every [P](registration-public.md) job with a nonempty issue comment by a user, available strictly before opening. Use the frozen events and later of comment creation or last edit. There are 114 tasks in eight projects. Keep all 114 regardless of thread length, language, apparent informativeness, proposed fixes or reader performance. The first preserved comment precedes opening by a median 6.4 days. Only 56 precede opening by at least a week. The frame may lack deleted or edited-away evidence. Keep the additional 53 jobs as zero-opportunity cases when reporting the implied difference over the full P assignment list under a comments-only policy.

For each job give a fresh text-only Opus writer the issue excerpt from P and the whole available issue thread in chronological order with dated public references. Keep code windows, patches, later comments and grades out of the writer. Ask for a short handoff that distinguishes decisions, evidence, proposed fixes and open questions, or abstention. Bound the visible memo at 460 Qwen tokens. Do not select text using the eventual answer. Never provide the writer the spelling leads.

Use three fresh Opus readers with the identical localized base, search results, tool restrictions, production edit grammar and grader as P+. Randomize task order and then reader order per task with a single stream seeded 3451201. These are new sessions, including the baseline, to keep the comparison close in time. Deliver one of the following.

1. The issue, earlier search results and code as in P+.
2. The same inputs with the complete dated discussion.
3. The same inputs with the handoff alone added. An empty handoff reuses the first input's outcome.

The longer thread has no artificial length penalty. Measure what each alternative costs. Direct delivery isolates the information choice from voluntary discovery. The searchable site has a natural join key, the issue number. This is a particularly strong raw retrieval alternative. Results cannot establish an advantage of any memory product, or the value of keeping information that its author intended to withdraw.

## Analysis

Use the original test endpoint, independent reruns, failure handling, stability assessment and eligibility of P. Both primary comparisons use the signed difference in job resolution. Compare memo versus base and memo versus discussion. Use task-level 97.5% intervals for the two contrasts, exact paired discordance, equal-project and leave-one-project-out sensitivity, with discussion versus base as descriptive. At a paired SD of 0.35, 114 units give about 78% power at ten percentage points. Report limits in each direction and avoid claims from mere absence of a detectable difference. As checks, separate by lead time of at least seven days since first comment, by one versus more comments, and by whether the full thread exceeds 460 tokens. Show reader token accounting separately from the upstream triage cost.

Inspect all discordant repairs against earlier evidence and the hidden tests, keeping possible exposure to direct solution proposals visible. Also disclose P+ base versus the new base on these same 114 assignments as a measure of repeat variability. If resource limits bind, retain only intact reader sets for paired estimates, list missing jobs and show extreme bounds for their scores. Do not add study arms or change membership in response to participant outcomes.
