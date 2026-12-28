# Reading later changes and remaining files

[Landing judgments](questions/channel-landing.tsv) were fixed in commit 6f27707 before the later search. The [original comparison](other-witnesses.md) and [witness key](witness-key.md) define the search and choice of cases. This note fixes conventions for reading returns. It follows collection of the later messages, before judging returns from them. One assessor has read many of these projects, including some later changes.

## What counts as a return

For each report, inspect up to eight later first-parent messages and the corresponding changes. Inspect the final file search separately. Use the position on the first-parent path to order the changes. Report elapsed days from the integrated change and the position gap. A message can refer to a later event within the same long discussion. A title alone can be ambiguous. A matching name or an edit to a file does not establish a return to the decision.

* C means a change specifically carries forward, uses, tests or documents the reported choice. The later change must do something with it. Unchanged code in context is insufficient.
* B means the later change challenges the choice, limits it, updates a material part of it or makes it unnecessary.
* R means a reversal of that choice. Distinguish this from carrying on with a contrary choice that had already won at the first landing.
* A dash means no such change found in the displayed sample. Keep cases with no later commits and cases with no later matching messages visible.

A label applies to one change. If more than one fits a change, prefer R, then B, then C. Cite every observed return, at least one reference per change. For a reversal or qualification at landing, describe the subsequent action in relation to the original claim. The goal is to find later work on the same substantive point. The design does not measure reliance on the earlier report.

## How to inspect the cited material

`l3.12C` denotes line 12 of the third selected later message. `d3.120B` denotes line 120 of its first-parent patch with the same diff options as at integration. The [patch viewer](../paper_lab/other_return.py) shows up to two neighborhoods centered on added or removed lines, with one line of context. It prefers distinct terms in the three lines, then terms in the changed line, overlap with the original file list, and occurrences up to six. It skips lines over 4,000 characters in neighborhood scoring and can truncate displayed lines. A second neighborhood needs a match and either multiple terms or a shared file. On ambiguity inspect the message, patch or file in more detail, still at the pinned revision. See the review notes for context. The search cannot find a patch whose message did not make the list.

For the tip, `z2.34I` uses the landing evidence codes. A plus indicates an explicit reason, as before. The final file search can return precisely the lines seen at integration or miss a line still there because another hit ranked higher. It cannot establish when or whether a decision changed. This is especially important when an obsolete document or an old release note survives. A current rule, a contemporary rationale and a historical reference are different findings.
