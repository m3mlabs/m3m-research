# Can the initial request find a change that touched these lines before?

This is a diagnostic of the archive on the public replay branch. The unit is a later request. We already know the sizes of the projects and the numbers of dated requests, line links and chains. We have inspected selected examples while building the dataset, including Click and mpmath. We have not run this ranking measurement.

## Freeze the query and the target separately

1. Query once with the title as it stood before the PR opened and the matching issue body. Do not read target code, the dated assignment header, subsequent discussion, graded patch, affected paths, Git blame, reviewer decisions or model output to form the query.
2. Rank all earlier task documents available in the exported worklog, one per integrated change, including their links and dates. Use the previous study’s [BM25 implementation](../log_lab/archive.py) and tie breaking. Compare reverse order of merge availability with commit ID breaking ties. Compute the uniform random expectation analytically. Each method gets the identical candidate set.
3. Evaluate only afterwards. A hit means one of the returned changes introduced a line that the current fix edited at least seven days later, as shown by the independent first-parent line screen. Multiple lines and multiple eligible predecessors still give one vote to this request. Retain unlinked and short-history work in the main corpus.

## Primary diagnostic

Measure the share with a hit in the first five documents among requests with at least one such line link and 20 or more earlier documents. Report raw counts and the mean per project. A list of five is a display depth, with no implication for an agent's search or token budget. Show depths one and ten, split by explicit prior references in the initial issue and by development, screening and reserved projects. The reserved-project diagnostic is descriptive. Exclude it from tuning. Keep repositories with shared work together.

I expect the lexical ranking to recover some earlier changes that recency misses, especially when the initial request names the issue. If simple search finds most witnesses, challenge any proposed memory intervention against that result. If it misses many, rerun with a realistic coding harness and observe what further file reads, Git, explicit memory calls and automatic triggers actually deliver.

A line link is a known target for this retrieval check. The old change could be irrelevant or misleading, and a better source could live elsewhere. The number of missed targets cannot estimate the benefit from m3m, the prevalence of missing decisions, or what a human or agent would ultimately find. Those require the independent content judgments and downstream comparisons in the [study design](scale.md).
