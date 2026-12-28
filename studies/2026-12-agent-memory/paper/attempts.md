# A write can fail before it reaches m3m

This descriptive check follows the [assignment study](ownership.md). We had seen all K store grades, examples of failed tool calls and counts of proposed commands. We had no downstream K+ or merged reader outcomes. Keep K’s scored endpoint unchanged. This check asks what an empty store means when Claude Code can reject a proposed operation.

Read the sealed trace of each of the 192 K writers. Take every visible Bash call with `m3m link`, `m3m update`, `m3m confirm` or `m3m retire`. Match by call identifier to the result, and verify each permission denial against the client’s own final list. Keep only the command digest, event positions, status, operation types, flags for the six final approval numbers and an error category. One call can contain several commands. Count the call once.

We examined requests for help separately. In this sample commands with `--help` have no other non-help memory write. Every remaining call supplies a reason, a JSON change, a flag to keep a reason, or a retirement. Matching text indicates a proposed write. A command can still have invalid arguments. A denied proposal is never executed for this analysis. Its text can name a ticket without stating a correct conversion.

A call returned normally if the client reported no tool error. Individual commands in a compound call can fail even then. We distinguish a permission denial from a returned tool error. Categorize the latter using the visible result preview. The categories identify a message about using the same endpoints, a blank starting line, a line beyond the end of the file, another selection problem or an unclassified message. These counts do not cover all command errors. Use the actual comparison of active records for the final state.

Count a later normal return only when the worker issued another non-help write call after receiving a denial. The later command need not address the same rule. We cannot attribute a decision to give up or try again to a particular response.

For scale, recalculate mean lookup coverage under a deliberately favorable imputation. Give every writer whose proposed writes were all denied a perfect target score and hold every other score fixed. This is the most those particular jobs alone could add to the observed average. A different harness could change every worker's behavior, including which operations were attempted or bundled. This exercise provides no bound on a different harness.

The material in `writer-attempts.jsonl` supports the tabulation in `writer-friction.json` via `review/attempts.py`. The internal extractor is `paper_lab/writer_attempts.py`. It checks the original receipt digests. Raw traces and shell arguments stay private.
