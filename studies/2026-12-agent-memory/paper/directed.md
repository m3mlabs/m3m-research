# Following the references that developers actually used

The [question audit](before-question.md) calls for one directed investigation per proposition. We finished both [shortlist readings](before-reading.md) and the pass over earlier messages. We know the results, including the 32 of 76 for which those materials jointly offered some complete witness. We have seen selected file histories. This stage estimates how much recovery we can **demonstrate** by searching with hindsight. It cannot tell us how well an unassisted agent searches.

## Seek an earlier witness

Work through all 76 accounts. Begin with the dated question, reply, identifying terms and any primary references. Look directly at relevant files, comments, examples, tests and commit histories. Include applicable earlier discussions where available. Seek a plausible counterexample or a qualifier, such as a conflicting example, a change of scope or removal of the original dependency. A documented contract can be violated in the implementation. When an earlier statement has since been reversed, preserve it alongside the replacement. It may explain a misunderstanding. Record the useful findings and unsuccessful searches concisely. This is a reasoned examination, with unequal effort and no guarantee of exhaustive search.

Use the [same cutoff and proposition](questions/targets.tsv) as before. Require every Git object to belong to the selected snapshot's ancestry and every recorded time to precede the cutoff. A later change can help locate a source but cannot serve as one. An event in the archive qualifies only in the version recorded before the cutoff. For additional public GitHub conversations require both creation and last update before the cutoff, using the host API. Retain only public object references, timestamps, line numbers, digests and our observations. Omit private data and the source bodies. Failure to read a URL leaves that source unchecked. A URL, issue number or name alone cannot establish what the source said.

## Separate the levels of evidence

Cite one or more locations for every case. Code each investigation according to its strongest supported reading.

* **G** means that earlier Git alone shows the minimum proposition, possibly across several files or revisions. Use a concrete dependency for constraints, an explicit expectation for contracts and an express explanation for intent. Keep those differences in the reporting.
* **A** requires material from the earlier event archive, including the earlier part of the same assignment. **W** requires a separately verified historical public discussion. Both apply the same standard for the content. Prefer G, then A, then W when more than one is sufficient.
* **I** means that a mechanism, precedent or partial statement helps infer or test the account, but we could not verify the minimum from these sources. **U** means we found no adequate lead. Identify unresolved cases and any disagreement with an earlier reading.

Record an optional warning for specifically observed contrary evidence, a succession of rules, or a narrower scope than someone might assume. These are case annotations, not a systematic survey of staleness. Count fresh coverage over the fixed searches, also showing all downgrades. Repeat the accounting without leading questions, without the most represented project, and separately by kind of question. Never turn the residual into a count of decisions that were unrecorded, should have been saved, or would have changed an outcome.

For reproduction, each source address in the reading files uses a path and a one-based inclusive line range, optionally preceded by a commit prefix and `@`. Use `~` for an entire commit message. `E` and an integer refer to a discussion event in the archive. `W` and an integer identify a public API receipt. For Git lines hash the bytes with original line endings. For host messages use the UTF-8 body, preserving line endings. The archive already has hashes for the cleaned versions. The offline checks verify references and arithmetic. Verifying the meaning requires reading the sources.
