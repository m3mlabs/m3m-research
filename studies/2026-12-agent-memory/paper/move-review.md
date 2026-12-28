# Replaying a response to a move

The [frozen inventory](moves.md) has 15,832 destination paths from 1,688 moves of one or more files. Of 2,688 production files with an eligible line and an edit at least a week later, 246 lost the line selected without seeing the edit. A total of 2,103 had at least one eligible line disappear. One project yielded a Git warning about skipped inexact rename detection. We have seen the Helm case and the inventory, including concentration by project. No m3m run on this panel has started.

## Selection

Use three lists. Require at least one week by committer date, irrespective of how many changes separate the two events.

* **Early** uses the line picked before the later content in files still present after that edit. It is our primary description of the cost of investigating moves for these placements.
* **Exposed** deliberately picks a subsequently absent line in a file that otherwise survives. It is the main diagnostic of whether responding to the move can restore a specific warning.
* **Deletion** uses the early line in a file gone on the next touch, excluding subsequent moves inferred by Git. Deleting the entire destination may also affect what review can see.

Within each list take one file per move commit by lowest SHA-256 of `file|project|move|source|destination`. Take at most 32 such commits per project by lowest digest of `queue|project|move`. Use the same encoding, paths and project keys as the inventory. This gives 383, 317 and 68 entries respectively. Reuse a job only when the repository, move, destination and actual selected line agree. Keep the three denominators separate. Across lists the same edit or move can occur more than once. The 32 cap limits the influence of a single project. Also describe equal project weights and omission of individual projects. There is no random assignment, user population or hypothesis test.

## Paired intervention

Use a disposable repository with native hooks disabled, local Git objects and fresh isolated stores. No project code, participant or network access. Use the optimized build of the same m3m 0.1.2 tag as the [tag reminder](helm-reminder.md). Use the existing full-tree safety check on all four revisions. Keep screen failures in the enrollment counts. Requiring a full safe checkout can exclude the motivating Helm example, which was studied separately with link fixtures excluded. Check the bytes of the old and moved files at all relevant points. Check explicit checkout conversions against Git. Report failures.

1. At the parent of the move link a pointer to the chosen line. It names the prior revision and asks the reader to verify whether that behavior still applies. Use the submitted line as is, retaining any automatic endpoint adjustment. No repair of refusals. Confirm the new proposal. Duplicate this isolated store for the intervention.
2. At the move measure full drift. For the response copy, confirm only if the store resolves the full endpoint at the destination, it covers the intended line and its saved text is unchanged. Inspect the actual text before confirming. Confirming only records that this mechanical criterion has passed. It cannot certify the validity of an engineering decision. Otherwise leave the record alone and report why. Do nothing in the other copy.
3. In both, just before the next edit, try a direct lookup on the destination line and a full drift scan. After the edit check range review against the parent and full drift. Keep whether the review lists the record and whether it marks it unchanged from the base. Also record what Git alone returns with a one-entry first-parent file history and whether first-parent blame of the selected destination line at the parent traces back to an earlier revision than the move. Report these as routes to history, without assuming the pointer’s words were in that history.

The primary diagnostic is the difference in **new review warnings**, a review listing when the record was absent from the parent’s full drift scan. Also report any return by review, the full scan, prior warning load and direct lookup separately. A changed alert count may arise from clearing a prior warning. Show changes of visibility even when a prior alert already existed. Report successful confirmations per new warning gained, without equating investigation with time or benefit. Count untouched markers in the early group. The approach can miss stale claims whose supporting line never changes.

Use the full selected denominator, count a selection refusal as a miss, and show bounds for unobserved cases. Show conditional results given successful placement and given a confirmation at the move. Do not replace weak or ambiguous cases. Use the same time guard as the historical citation replay. Recover interrupted operations by restarting the exact job and record any operational change. Save the selection and test the reconstruction on the recorded versions before interpreting the outcome.
