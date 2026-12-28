# A release check for real handoffs

The [three-way comparison](release-check.md) showed that an old rule and a missing rule could give equally low completion but different risks. We saw all A grades and all routine H results. This additional diagnostic is set before collecting any [assigned handoffs](ownership.md) or their [readers](continuity.md). It uses those exact submissions. It changes no grades, sessions, treatment, order, power assumption or stopping rule.

## Prediction and measurements

If assigning the handoff gets a useful decision across to a later session, more deployments should pass the original repository checks and satisfy the current requirements. An ordinary session that starts from an obsolete record may look successful to the repository even though the deployed values are wrong. For upkeep specifically, replacing the old decision may reduce wrong acceptances as well as increasing completions. For capture, carryover could also turn an appropriate stop into an accepted error. Report all directions.

Restore the two original release tests in each reader submission. Require the original test and runner digests from A. Run the pair twice in fresh isolated processes. For every completed pair in the frozen 64-history K+ schedule classify both outputs as blocked by these tests, accepted and correct under the hidden check, or accepted and wrong. Treat an unstable result as blocked and disclose it. Show the full transition matrix for named handoff versus routine. Also require review when the agent explicitly requests a check, and separately when a request or an unresolved assumption appears. A hold counts as blocked. These are hypothetical gates, with no information about what a real reviewer would have done.

## What the two sessions cost together

For each matched history sum weighted token use over both sessions in each arm. Use the primary weights of one for fresh input, 0.1 for cache reads, 1.25 for cache creation and five for output. Independently price the change in blocked and incorrect releases. Define a positive margin as resources saved by assigning and naming the handoff.

`margin = routine cost − named cost + D × (routine blocked − named blocked) + W × (routine wrong − named wrong)`

Report extra token cost alone. Give one illustrative penalty D of 50,000 fresh input equivalents for delay and W of 50,000 or 200,000 for an accepted error. Both amounts appeared in the earlier [reader scenarios](margins.md). They are arbitrary exchange rates. The latter scenario makes a wrong release four times as costly as a delay. Report the paired means and descriptive 95% t intervals across jobs, separately for the whole set, the 32 initial capture jobs and the 32 initial upkeep jobs. Show the independent contribution of each rate so that a reader need not accept either price. In case of incomplete enrollment count both missing and unpaired sessions and restrict the calculation to complete pairs.

This sensitivity addresses whether the original tests would admit the altered export. K+ separately reports intake correctness and the chance that both tasks were solved. The two branches have separate release processes. No estimate here values a validation failure, serving infrastructure, storage, permissions, delay from human review or the return to applying a record more than once.
