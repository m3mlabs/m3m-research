# What would a handoff have to cost?

A descriptive decision analysis while assignment and scoring are separate. This adds no new model calls, excludes no jobs and does not change any hypothesis test. It uses the [registered reader cost scenarios](audit-rules.md) and the primary job and history records.

## Reader margin

Measure the largest extra cost per later assignment that the reader results alone would support. Keep both the absolute difference in token use and the effect on unattended job completion. Price tokens in fresh input equivalents, separating input, output, cache hits and cache writes. Use all six weight scenarios in `paper_lab/effects.py`. The weights describe resource tradeoffs. No subscription invoice or market price is estimated.

For a job, let C be the cost of the comparison reader and T the cost of the reader with the intervention. Let Y be the change in complete-job resolution, taking values -1, 0 or 1. For an illustrative fixed loss L per unresolved job, the maximum affordable extra expense per exposure is

`C - T + L × Y`.

Report the paired mean in token equivalents with a descriptive 95% t interval for L equal to 0, 50,000 or 200,000. The first scenario values only inference. The others ask how high the acceptable expense becomes if unresolved work entails a small or large follow-up. A request for clarification can be a good decision. These values pool it with other unresolved jobs only for a narrowly unattended objective. This gives a sensitivity calculation. We have no estimates of actual incident costs. The margin excludes the costs of creating, maintaining, locating, authorizing and serving records outside reader sessions. Negative values mean the reader comparison leaves no positive budget in that scenario.

Use full and incomplete archives separately. In A compare current versus ordinary archive. In B compare current versus July. In H compare carry versus bypass, including the known zero differences. In S compare current with the automatic archive join. In C compare linked and inline. Show how stable the reader margins are to token weights. Do not call the best observed margin a realized saving.

## Repeated exposure and actionability

For an illustrative portfolio in which a fraction q of later jobs lose the agreement records and the rest have the full archive, combine A reader margins as `(1 - q) × full + q × expiry`. Report q of 0, 0.01, 0.05, 0.10, 0.25 and 1 and any point between 0 and 1 at which the sign changes. The portfolio describes the designed integrations only. It cannot reveal how often real requirements go missing. A single record reused N times could support N times the average margin if the same effects persisted, before any costs of refreshing, interference or permissions. A record never reused brings no reader savings.

In H both writers do the same engineering job and see the same approved decisions. Attribute only the within-job difference in total usage between starting with July records and starting without them to that upstream intervention. Count actual attempts even when nothing changed. Compare the combined reader and writer cost of these two paths wherever both costs are observed. Keep the incremental benefit of carrying each result relative to its own bypass separate. A bypass is a counterfactual branch after the same work. No worker was assigned to do the job with memory tools disabled. Thus the cost of creating a record in isolation remains unidentified.
