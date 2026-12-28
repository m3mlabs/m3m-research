# Reading the evidence for reports from another venue

These are coding conventions for the [comparison](other-witnesses.md). They accompany the [claims](questions/channel-targets.tsv), which were fixed before collection. They precede rating residual evidence. The same assessor made the earlier readings. There is no independent adjudicator.

## The material inspected

Each numbered record identifies one report by its first reading number in [the ledger](channel-readings.csv). The next two characters in the claims file record initial judgments. D indicates a direct account, A an ambiguous attribution or open proposal and I an imported release notice. S marks a project choice or property, E an outside constraint or practice and P a process decision. A dash in the last field means there is no specific rationale to search for.

The landing file lists the files touched by each change and defines the passage IDs. A reference such as `p4.51` points to line 51 in the unified patch, in the fourth passage displayed. The file list, parent and landing commit allow locating the patch. The prefixes are as follows.

| Code | What the line is in |
| --- | --- |
| o | Original report, excluded from all comparisons |
| p | Change relative to the first parent |
| m | Landing message for an issue or review case |
| t | Another message in that assignment by integration |
| a | An earlier first-parent message at the same project |
| b | A dated message on a different assignment in that project |
| f | File in the integrated tree |
| l | Later first-parent message |
| z | File at the last observed revision |

The exact release and [collector](../paper_lab/other_witnesses.py) define the bounds. Numbered message and patch passages run up to 600 characters after masking and normalization. Long local conversations include the opening passages of the neighbors and available descriptions. At each additional search, show at most one passage per message, rank by distinct terms and occurrences, then prefer recent first-parent positions or message dates. Files use literal matching on nonbinary lines of at most 4,000 bytes and rank ties by path and line. Show up to two neighborhoods per path. Some generated lines, long links and author fields disappear or shorten. Terms are substrings and may hit unrelated content. Search runs over the entire integrated tree to allow retrieving explanations outside the patch. That can also return the very same lines already seen in the patch. Count each claim once in the combined result. An overlap between this search and the diff cannot demonstrate independent corroboration.

## At the change

Record D, A or I again after checking attribution. X denotes readings about different substantive points. If two different details describe one constraint for the same decision, group them and use the first direct report. Flag a restatement even if it paraphrases. The last two letters classify the net result and status.

* L means the observed change carries out or specifically verifies the choice. O means it does the opposite. W marks partial adoption or an important qualification. U is unresolved in the inspected material. N marks an external, incidental or procedural claim that this change could not itself implement or verify.
* R marks a reversal, including a superseding decision in the same message. B marks a challenge or significant qualification. A dash means neither found. This field concerns the report, so a workaround that later becomes unnecessary can still be accurate as a historical account.

Cite a strongest witness for each contributing source. S marks an explicit statement of the specific choice, I an equivalent implementation or example and H a partial clue. O marks opposition. Y with a plus can mark an explicit reason without a clue to the choice. A plus means the cited evidence explicitly supplies the same reason or a substantive part of a compound reason. Use a star for an identifiable copy, quotation or restatement explicitly dependent on the report. Identical code in a patch and file is handled by the union. A dash in the witness column means no witness was identified. Common subject matter, a nearby identifier or an unexplained default does not suffice for a reason. A brief note explains the comparison and any uncertainty.

## After the change

The later file is collected only after the landing judgments are frozen. A historical statement, qualification or reversal can itself be a reason to preserve a link. It is not proof of extra saved work. Read the later ledger separately from the test of what was available at integration.
