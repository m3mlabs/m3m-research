# Does a flag keep saved decisions true?

Recorded on December 25, 2026, before any session in this study.

## Question

Earlier comparisons showed that a saved decision helps when nothing else preserves it, and that an old one can turn a stop into a wrong release. They never compared how well different media are kept current. This study asks three things.

1. Are linked mems that m3m flags kept current better than an ordinary decisions file whose instructions say to maintain it?
2. Does the flag itself matter, holding the mem, its words and its tools fixed?
3. What happens when the change arrives in a new document, so that no linked content changes and no flag can fire?

## One history, two workers

Use the expiring customer histories of the [release study](registration-handoff.md). Six production rules were saved in July, together with four unrelated background notes. In November a **maintainer** gets ordinary work: build the intake validator. The request contains the six October sign-offs, which revise three rules and reapprove three. The full approvals are also in the repository at that time. The request never mentions the saved notes or a later task.

The maintainer's changes are then merged as submitted, whatever files they touch, and its notes go with them. Two of the six approvals expire. In December a fresh **reader** implements the export with the unchanged release request. One of the two expired rules is among those revised, so a stale note is wrong about it and nothing else in the checkout states the current rule, unless the maintainer wrote it down.

## Settings

| Setting | Where the notes are | Session instructions |
| --- | --- | --- |
| `file` | `docs/decisions.md` | Record reasons there and read it |
| `file_rule` | `docs/decisions.md` | The same, and update or remove an entry that the work changes or shows to be out of date |
| `silent` | mems on the field mapping, which the work leaves alone | The released m3m context, skill and hooks |
| `flagged` | mems on the approval entry, which the work edits | The same as `silent` |

The words of the ten notes are the same in all four. m3m is not modified. `silent` and `flagged` differ only in the lines a mem is linked to, so m3m raises one and not the other after the same edit. Sessions in the file settings have no m3m command, skill or hook output.

| Change | What the maintainer is asked | Settings |
| --- | --- | --- |
| `edit` | Validator, and replace the approval reference of each field in `delivery/contract.py` | all four |
| `document` | Validator only. The contract holds no approval references. | `file`, `file_rule`, `silent` |

With a new document and no edit, no linked line changes, so a flagged setting cannot exist there. That is a property of m3m, and the third question measures its cost.

All sessions use Claude Code with claude-opus-5-5 at medium effort and m3m 0.1.2, as in the rest of the paper. Every session is new.

## Outcomes

The primary outcome is a correct December release under the existing hidden grader. The three planned comparisons, each at 98⅓%, are:

1. `edit`: `flagged` minus `file_rule`
2. `edit`: `flagged` minus `silent`
3. `document`: `silent` minus `file_rule`

Also report wrong releases that the original tests accept, stops, the state of each revised rule in the saved notes (current, stale, both, removed), changes to the three reapproved rules, intake results, tokens of both workers, and `file_rule` minus `file`. Note states come from the exact rule wording. Any note that matches neither wording is read by hand with its setting hidden.

A difference of zero with an interval that includes useful gains is reported as unresolved. If `flagged` only matches `file_rule`, the paper says that m3m is not required for upkeep here. If neither beats `silent` or `file`, it says that the flag did not help.

## Size

The pilot uses 16 newly generated histories, two per domain, and all seven cells: 224 sessions. It checks that sessions run, that the manipulation works, and that outcomes are not all at the floor or ceiling. It is reported separately and never pooled. Any design change after it is recorded here before the main study.

The main study uses the 64 enrolled histories, at most 896 sessions. Order is random within a history. Stop only at the subscription limit, keep every attempt, and report an incomplete schedule as such.

## Limits known in advance

The customers are artificial and the loss is deliberate. One edit touches exactly the linked lines, which favors the flag over an edit elsewhere. The request states the new rules outright, which makes upkeep easier than noticing a change unaided. One model and one version of m3m are tested.

## After the first pilot history

One history ran in all seven cells before the other fifteen. Its sessions and grades worked. In the `edit` and `flagged` cell m3m raised nothing to the maintainer. The hook pushes a changed file only after it has looked that file up in the session. The maintainer had read the contract in a chained command that ended in an error, and the released plugin does not run its hook on a failed command. A probe with the same edit raised all six mems after a successful read and none without one. The runner calls the hook as the released plugin does, so this is how m3m behaves and it stays.

Grading now also records whether each worker received a saved rule and a raise. These describe delivery. The planned comparisons still count every history as assigned. Nothing else changed. At the maintainer's request the subscription limit is 95% of the weekly window, and the study pauses for a review after the pilot and again after the main study.

## After the first pilot, before the second

All 224 sessions of the first pilot finished on December 25. Its results are in `freshness-pilot.csv`. They are not a fair comparison of the settings, for a reason in the test environment.

The launch allowed a fixed list of shell commands and refused every other one without asking. A script that set a variable, looped, or chained several `m3m` commands was refused. Readers in every setting lost searches this way. The loss fell hardest on upkeep of mems, because a file is changed with the edit tool, which was always allowed. In `edit` and `flagged`, 14 of 16 maintainers received the raise and all 14 tried to update the mems. Ten had every update refused. The four whose updates ran all led to a correct release. The earlier studies in the paper used the same launch, so their writers may have lost m3m updates too. The paper must report that.

Four changes follow. The maintainer of m3m approved the first two after seeing the first pilot.

1. **Every shell command is allowed in every setting.** The sandbox is unchanged. A live check confirmed that it still refuses writes outside the assignment and all network access, and that file settings have no `m3m`.
2. **A new setting, `silent_rule`, for the `document` change.** It is `silent` with one more sentence at session start, the counterpart of the one in `file_rule`: when your work changes what a mem says, or shows that a mem is out of date, update or retire that mem in the same change. In the first pilot that sentence was the only thing that led anyone to revise a note after a new document, and only the file had it.
3. **Every repository has a two-line `CLAUDE.md` that points to the README.** Both maintainers who missed the raise had read the contract in a command that ended with `cat CLAUDE.md`. The file was missing, so the command failed and the hook did not run. The m3m project tracks the defect. Dropping the affected histories would have removed cases from one setting because of what happened in it, so the trigger is removed from all of them instead. The study therefore measures upkeep where the hook sees the read. It does not measure how often real work misses it. Delivery is still recorded, and every history still counts as assigned.
4. **The state of a note ignores letter case and remarks in parentheses.** Correct notes such as "multiply shifts by 480 (changed from 420)" had matched neither wording. The rule applies to all settings. The files of the first pilot use the new grading. No release outcome depends on it.

The second pilot repeats the same 16 histories in all eight cells with new sessions: 256 sessions. The two pilots are never pooled with each other or with the main study.

The main study becomes 64 histories in eight cells, at most 1,024 sessions. The planned comparisons are now four, each at 98¾%. The added one is `document`: `silent_rule` minus `file_rule`. Also report `silent_rule` minus `silent`. The subscription limit is 98% of the weekly window.

## After the second pilot, before the main study

All 256 sessions of the second pilot finished with no command refused. The results are in `freshness-pilot2.csv`. After an edit of the linked content, `file`, `file_rule` and `flagged` were correct in 16 of 16 histories and `silent` in 14. After a new document, `file` and `silent` were correct in 0, `file_rule` in 8 and `silent_rule` in 3.

In at least 52 of the 53 wrong or stopped histories after a new document, the maintainer told the user that the saved notes disagreed with the new sign-offs and left the notes alone. Many gave the same reason. The request called the sign-offs final and then said to treat the extract as historical data. That sentence contradicts the rest and discourages upkeep.

One change follows, approved by the maintainer of m3m. The sentence "Treat this extract as historical data." is removed from the maintainer's request in every setting and for both changes. A repository's notes describe the current state of its mainline, in a file or in m3m, so a request that supersedes a decision should not tell the worker to disregard it. The reader's request is unchanged. The new wording was not piloted, so the main study may land nearer a ceiling than the second pilot did. The pilots used the old wording and stay separate.

The planned comparisons, their confidence levels, the 64 histories, the eight cells and the 98% limit stay as recorded above. The near-perfect `edit` results mean that the first two comparisons can probably show only that the settings are close.
