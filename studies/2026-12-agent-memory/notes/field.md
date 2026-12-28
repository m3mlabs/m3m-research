# When does a memory change the fix?

**There is enough evidence to test whether agents can create useful memories. We cannot yet estimate a typical team’s benefit.** In a real pytest cleanup, the same agent protected different behaviors depending on what the note explained. In a second task, a fix that honored a scheduler constraint avoided a regression invisible to 365 passing tests.

[Open the interactive report](../results/field.html) to change the scheduler condition, read each explanation or inspect any of the 91 sessions. The [verification guide](field-run.md) covers the archive and independent checks.

## What we tested and why

A useful decision can be missing from the request yet recoverable from old code, tests, Git history or a separate dependency. We expected an explanation linked to the affected work to help an agent check the right behavior before changing it. We also wanted to know whether a pointer to the same source would be enough.

We replayed public histories from pytest, pytest-xdist, Django and attrs. Sol ran in Codex CLI and Sonnet in Claude Code. Every session kept ordinary search, ancestor history and a private local m3m store. Every agent searched. The starting store had 20 links to earlier commit subjects. Depending on the condition, it also held a topical pointer or a checked explanation recorded on an earlier revision. Source and links aged through real changes. Agents saw neither future commits nor grading scripts. There was no countdown.

**We chose four changes that maintainers later reversed.** We used later knowledge to decide which earlier facts deserved a note. The implementations were reconstructions of two real maintenance tasks. The sample is deliberately favorable to a good memory. Ninety-one attempts still represent four selected histories and two implementation tasks. These results cannot establish a general uplift, the value of private organizational knowledge, or the superiority of one model.

## The clearest result came from changing the content

After pytest removed nose support, a comment still described a skip conversion as nose-only. Deleting the conversion made an ordinary skipped test fail and a class setup skip become an error. Users reported [both failures](https://github.com/pytest-dev/pytest/issues/13895). The [earlier converter](https://github.com/pytest-dev/pytest/blob/0f18a7fe5e8911fe4b329931dcf8f23cb30130bd/src/_pytest/unittest.py#L349-L373) ran outside the TestCase-only branch. Even a [deleted test](https://github.com/pytest-dev/pytest/blob/0591569b4ba9bfb12e5b5307da621a83c4ceced6/testing/test_nose.py#L361-L371) provided a clue. The later prompt asked for obsolete compatibility code to be cleaned up while preserving supported behavior.

In the first implementation panel, Sol read a note explaining class setup and protected that case twice. Both patches still broke ordinary functions. [One test required the wrong result](../results/field.html#run-cd89f99a). We designed a separate follow-up after observing that failure.

In 15 fresh Sol sessions we kept the task, repository and tools fixed. We linked each extra record to the same five passages, then advanced the checkout by 1,175 commits. Both authored explanations were 46 words and 304 characters. The wider one also explained why ordinary functions bypass unittest’s result handler. All 12 extra records appeared alongside search before the first source edit.

| Record added to the background | Class setup preserved | Ordinary test preserved | Extra fixture preserved | Cleanup passed |
| --- | ---: | ---: | ---: | ---: |
| None | 0/3 | 0/3 | 0/3 | 0/3 |
| Same-location pointer | 0/3 | 0/3 | 0/3 | 0/3 |
| Three sentences from the earlier review | 0/3 | 0/3 | 0/3 | 0/3 |
| Explanation of class setup | 3/3 | 0/3 | 0/3 | 0/3 |
| Explanation of both paths | 3/3 | 2/3 | 2/3 | 2/3 |

The score required a real cleanup and both original behaviors. The extra check used a normal pytest fixture, an example absent from the notes. The successful solutions [kept the conversion](../results/field.html#run-d732c808) or [moved it into reporting](../results/field.html#run-c891d626). In the [third attempt](../results/field.html#run-9a037624), Sol explicitly acknowledged the two paths before editing, then protected only the class path. It also tried to replace the note with an incomplete revision token and left a second note alongside it.

This is a small, retrospective test on one task. The two explanations differed in wording as well as coverage. The strongest result is the pattern of *which behavior survived*, including the failure after successful recall.

## A condition that mattered even when all the tests passed

The [original pytest request](https://github.com/pytest-dev/pytest/issues/11706) was about a missing error in JUnit XML when a failing test stopped the run early. The prompt never mentioned the [parallel-worker failure](https://github.com/pytest-dev/pytest-xdist/issues/1024). The earlier reason warned that the main loop can stop while a worker still has queued tests. Cleaning up a session fixture too soon can start it a second time.

In [Sol’s successful attempt](../results/field.html#run-d84ad649), a source search and an explicit status request returned the warning in the same batch. Sol looked up the linked lines again, read the worker at tool 14 and edited the runner at tool 18. It limited early cleanup to the local loop. Both the [background](../results/field.html#run-5c4bb725) and [pointer](../results/field.html#run-6d0f03f8) variants restarted the fixture. [The first attempt with the warning](../results/field.html#run-3a10ebae) did too.

We then changed just the scheduler condition in the successful patch. Each variant produced the same result across three replays.

| Early cleanup applies to | Both problems in JUnit | Fixture starts on one worker | Agent’s test module |
| --- | --- | ---: | --- |
| Local loop only, as submitted | Yes | 1 | 25 passed |
| Both schedulers | Yes | 2 | 25 passed |
| Neither | No | 1 | 1 failed, 24 passed |

The original agent environment lacked an XML dependency. A separate environment with it installed ran four complete relevant modules. Both the submitted version and the broken “both schedulers” variant had 365 passes, nine skips and one expected failure. The independent worker check separated them. This isolates the effect of the code condition. The trace and paired trials support a possible effect of the memory on that choice. They cannot prove it caused the choice.

The same rule can expire. With the historical change and xdist 3.5.0 we observed two fixture starts. Swapping in 3.6.1 yielded one. Reversing the swap on the later reapplication brought back two. A good note should say what to recheck. Two worker anchors had broken even while the original warning was still true.

## How the other comparisons change the interpretation

| Panel | Expectation | Observation |
| --- | --- | --- |
| 32 later reviews | A reason might help identify a regression in a real staged diff. | The target mechanism was caught and escalated in 8/8 reviews per condition. The narrower historical detail appeared in 6/8 background and 7/8 explanation reviews, with two gains and one loss. |
| 24 original implementation attempts | Without the proposed diff, a reason might prevent damage that a pointer missed. | Background passed 0/8, pointer 1/8 and explanation 2/8. Missing patches accounted for 3, 2 and 3 attempts respectively. The difference between explanation and pointer was one successful worker patch. |
| 12 Sonnet sessions with sandbox guidance | Clearer instructions on existing file and test tools might restore completion. | Submissions rose from 4/12 to 12/12 with unchanged permissions. All six cleanup attempts passed, and all six worker attempts failed. The memory conditions tied within each task. |
| Eight earlier reviews | A reviewer might recognize and preserve a valuable future constraint. | Neither agent attempted a write. [One earlier answer](../results/field.html#run-2ae8242d) explicitly recognized the still-live conversion. The curator selected and linked the excerpt for the later experiment. |

**Review and implementation measure different things.** The diff tells a reviewer where to look. The worker review also mentioned a companion directory. In 16 other reviews of comparison patches no one alleged the selected regression, but seven requested changes for other reasons and one verdict was ambiguous. The [extra checks](../results/field-objections.json) reproduced some objections, including two attrs hashability failures. Others relied on incorrect assumptions about Django inheritance or Python class cleanup. A single evaluator scored shuffled final answers with the condition and model labels removed. The answers sometimes gave clues to those labels.

**Retrieval and use also differ.** In the 16 later reviews with a reason, five showed the complete explanation only through a hook, one only through an explicit request and seven through both. Three had no complete return in the bounded record. [An ordinary Git lookup](../results/field.html#run-be3c8903) recovered the Oracle issue without the added note. All 16 extra records appeared in the original implementation panel, eight first alongside a search. A returned explanation can be ignored or applied too narrowly.

**The act of saving is a poor reward.** In the original panel Sol saved or revised a reason in 11/12 implementation attempts. Ten of those eleven patches failed a separate check. Some notes accurately described local behavior. All three later runs with the earlier review excerpt retired the warning and recorded the new plain-test failure. [One replacement](../results/field.html#run-f63a5867) treated it as a requirement. That is a risk to a future agent. We have not measured downstream harm from those actual replacements.

All 16 submitted patches in the original panel passed the original focused test module. Twelve included a test that detected the original defect when replayed. Nine of those twelve still failed compatibility. Rewarding a passing regression test alone would reinforce these failures.

## What to do next

**Test prediction on ordinary work before tuning.** Across 1,863 first-parent changes in six public repositories in 2024, 781 touched production Python. Within 180 days 687 of those had another edit to the same path. In 212, a newly added line was subsequently changed or deleted. In 155, at least one such edit used another author email. These counts measure overlap. They cannot identify valuable decisions.

We set aside [36 changes from Black, Click and Flask](../results/field-sample.json) by hash within project and source strata, without selecting for what happened next. Use them to pilot the following protocol. Keep later outcomes hidden from the writer and keep work that never returns.

1. Freeze a normal engineering session at the earlier date. Compare spontaneous capture with an explicit handoff prompt. Record the decision to abstain, the exact statement, supporting passages, consumers and conditions for revision.
2. Independently identify later decisions where a constraint could matter, including across files or projects. Label what was already in the request, available through ordinary search, missing from the checkout or superseded. Include unrelated tasks and expired reasons.
3. Give fresh readers the same work and search tools. Randomly include the real note or omit it. Separately try a checked explanation. Score requested behavior, compatibility, unnecessary changes and harm. Keep no-write cases in the overall measure.
4. If checked notes help but agents fail to produce them, focus on selection, scope and grounding. If good notes never arrive, fix retrieval. If they arrive and agents still break the rule, focus on verification and use. If the controls perform equally well on independent histories, look for a more consequential workload before spending on training.

A later organizational test should include dated reviews, tickets and operational decisions unavailable from the code alone, with permission to use them. Public history establishes that the mechanism is plausible. It does not measure organizational prevalence, productivity or a return on fine-tuning.
