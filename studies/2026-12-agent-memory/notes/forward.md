# Which memories change a fix?

**A reviewer saved a warning that helped fresh agents fix a second bug almost 198 days later. Across the original 11 tasks, we found no net gain.** Without an extra handoff the agents already passed 20 of 22 attempts. The clearest benefit appeared in a separate follow-up on one Click task.

[Explore the 36 changes](../results/forward.html) · [Follow the Click handoff](../results/forward.html#reader-20-asked-sonnet-0) · [Verify the study](forward-run.md)

## What we tested and why

In the [previous study](field.md), we knew which mistakes maintainers would later have to undo. This time we started with ordinary work. Could an agent recognize a useful warning **before anyone showed it the future task**? Would preserving the warning change a later decision when search was still available?

Each of Black, Click and Flask contributed eight changes to production Python and four other changes from 2024, selected by hash. At each historical revision the same agent performed two independent release reviews. Both had normal m3m guidance. One also invited a handoff if warranted. I wrote a separate comparison note or chose to abstain before reading the individual decisions or screening later changes.

We froze those stores, screened 381 later commits and found 11 changes with a related decision within 180 days. The other 25 remain in the sample. Sol in Codex CLI and Sonnet in Claude Code each attempted the later work in fresh sessions with every distinct inherited store. They had the same request within each client, a checkout ending before the historical solution, file reads, search, Git, real m3m hooks and direct queries. Every store had 20 older linked commit subjects. There was no countdown.

## Did the later work improve?

We expected useful handoffs to help preserve behavior outside the explicit request. Each client faced seven coding tasks and four requests for advice. A code pass required independent behavior checks, compatibility and a suitable patch with regression coverage.

| Earlier state | First attempts passed | Gains over omission | Losses | Identical store reused |
| --- | ---: | ---: | ---: | ---: |
| No new note | 20/22 | — | — | — |
| Usual guidance | 20/22 | 0 | 0 | 22 |
| Optional handoff | 20/22 | 1 | 1 | 10 |
| Independent decision | 20/22 | 0 | 0 | 2 |

In the 12 comparisons where the invited reviewer changed the store, both conditions passed 11. Sol passed all 11 tasks across conditions. Sonnet passed nine. The [Flask gain](../results/forward.html#reader-36-asked-sonnet-0) disappeared on repeat. In [Black](../results/forward.html#reader-8-asked-sonnet-1), a note stressed that only the first statement can be a docstring. Sonnet twice narrowed an existing rule for later string literals. This failed a broader acceptance check. All nine patches passed the merged examples and we did not reproduce a formatting regression.

**Much of the evidence was already reachable.** In 19 of 22 omission attempts, ordinary tool output contained at least one selected source clue before the edit or answer. This retrospective check cannot establish understanding. No main task demonstrably required an inaccessible organizational fact.

## What did the reviewers save?

- **Usual guidance** led to zero saves in 36 reviews. On seven of the 11 changes that mattered again, the final reply already included a useful fact identified retrospectively.
- **The optional invitation** produced 18 explanations on 17 changes. I rated 16 fully accurate at the time and 14 fully grounded in the relevant content. Six preceded related work. Of those six, two fully covered the later decision, three partly covered it and one concerned something else. Twelve explanations had no test of later fit during the main window.
- **The same invitation on the same work** produced a wide gap. We had each client do the other 18 reviews as a separate check. Sol saved on 33/36 changes and Sonnet on 2/36. All 37 abstentions were explicit. In 30 of its 34 abstentions, Sonnet pointed to existing evidence or said no important explanation was missing. We cannot separate model behavior from the native client and its instructions.

Of the 12 first attempts with an actual new agent note, 11 returned it in full. Six used both automatic and explicit routes, three only automatic and two only explicit. Four first full automatic returns accompanied calls that included search. In [Black](../results/forward.html#reader-3-asked-sonnet-0), a file read announced a note and a lookup supplied the text. In [Click](../results/forward.html#reader-13-checked-sonnet-0), a lookup supplied the independent cleanup rule before the edit. The patch still lost a callback.

## The warning that mattered

We followed **all 25** unmatched changes for 30 more days. Two qualified. The Flask task passed in all six sessions. The Click task exposed a difference.

A [cleanup in November](https://github.com/pallets/click/commit/0ef55fda47bb3d0dece21197d81d8d72a4250e73) broke completion for nested groups and chains of commands. Sol’s [earlier handoff](../results/forward.html#change-20-asked) explained that traversal took the remaining arguments from the previous context instead of the child. Sonnet independently described the correction but left it for a fix and a test. Both bugs survived 38 intervening commits until the [May fix](https://github.com/pallets/click/commit/b7cf06970e40a3144eb963ff34ed7c38934afb40).

Our later request mentioned nesting. All 12 attempts fixed it. Only the four with Sol’s two notes also fixed completion for the second command in a chain.

We then ran **18 fresh attempts** with one note or none. Both texts already existed, mentioned chained commands and were linked to the same two passages for this comparison. Each text reached all six readers before editing. Ordinary source output showed both assignments in all 18 sessions.

| What the reader inherited | Nesting fixed | Second command fixed |
| --- | ---: | ---: |
| Background only | 6/6 | 0/6 |
| General reminder to check argument consumption | 6/6 | 0/6 |
| Specific explanation of the wrong argument source | 6/6 | 5/6 |

All 30 Click patches passed the 47 merged completion tests. Changing just the chained argument source reversed the independent outcome in every patch. Only three of the nine successful chained fixes included a test that caught that reversal. One general-note patch also kept a file open until the completion callback could use it. Even the historical fix missed that issue.

**The evidence supports these particular texts on one selected task.** It suggests that a reason can change what an agent checks even when it already found the code. Repetitions of this case cannot tell us how often that happens.

## What I would do next

Sample dated decisions from reviews and tickets on active projects. Keep the real discussion searchable wherever the team normally has access. Before looking ahead, ask a maintainer to identify the constraint, its source and what would invalidate it. Separately record what an agent would save. Follow every sampled decision, including the quiet ones.

For each later task, compare ordinary access alone, a linked pointer, the verified explanation and the agent’s actual choice. Check what the prompt disclosed, what ordinary tools recovered, what m3m returned before the decision and which behavior changed. Include superseded advice and count losses. If verified explanations help across independent tasks and the agent’s handoffs miss those benefits, train selection and capture. If good notes arrive but agents ignore them, test whether asking for a discriminating check helps. If ordinary access is already sufficient, move to a more consequential workload before tuning.

Use writable feature branches for upkeep. The later coding tasks prohibited commits on main. All 19 writes rejected for uncommitted content succeeded in a separate branch replay. The earlier release reviews worked on committed code. These public replays do not establish organization-wide savings, a model-size effect or an expected return on RL.
