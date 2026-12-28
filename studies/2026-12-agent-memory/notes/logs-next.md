# A prospective test of whether memory adds value

The [larger study design](scale.md) supersedes this feasibility proposal. Its [sample planner](../results/scale.html) shows why 30 assignments are too few to guide an investment decision.

**Should we invest in preserving new information, surfacing what already exists, or helping an agent check what it reads?** The [public experiments](logs.md) show all three mechanisms could matter. They cannot estimate the share of real work that benefits.

## Start with the work, including tasks where nothing is missing

With a consenting team, enroll the next 30 consecutive coding assignments handed to a fresh session in one repository. Use this as a feasibility study. Record eligible tasks, inaccessible tasks, repeats, exclusions and tasks with no relevant earlier decision. Include routine changes. Keep a separate list of expensive incidents chosen from a fixed period by a severity rule agreed before inspecting the evidence. Never combine that list with the consecutive sample to estimate frequency.

Before model runs, ask the owner to record the following in a private grading sheet. Allow “none” or “unknown.” Keep the ordinary task request intact.

| Field | Record before observing the agent |
| --- | --- |
| Task | Stable ID, time, parent revision, normal request and permissions |
| Decision | The affected caller or workflow and a choice with a testable consequence |
| Prior evidence | What an earlier worker knew, when, supporting evidence, contradictory evidence and what it superseded |
| Reader access | Which sources the new reader could access at assignment and any restrictions on sharing |
| Check | A reproducible test or a masked owner judgment, plus a working positive and failing negative control where possible |
| Consequence | Expected consequence of a wrong choice and basis for severity. Record actual review cycles, rollback or incident cost separately if later observed. |

Preserve only authorized material. Run shadow attempts outside the live project and team store. Use a separate reader identity with the same access for each condition. Do not transfer restricted facts via a memory. Keep the owner’s answers, future changes and grader out of all reader environments.

## Locate the gap

Freeze the actual checkout, Git graph, tickets, reviews, permitted logs, ordinary final answers, existing memories and search configuration at assignment. Save the results of ordinary automatic retrieval using the unmodified request. A second reviewer should try to locate each owner claim in that snapshot and submit the best supporting passage before seeing the agent outcome.

Distinguish what the prompt already states, what the code or tests imply, what only the archive explains, and what was known earlier but absent from the permitted snapshot. Mark conflicts and access restrictions separately. A failed search is weak evidence of absence. If nobody had specified the expectation, measure whether the reader asks a useful clarification. Never credit earlier capture for a decision first made later.

## Compare routes before optimizing the writer

Replay every enrolled task, including those with no identified decision, in fresh sessions with the same model, client, permissions and tests. Keep current search available throughout. Randomize order within task. Start with a single client and a frozen retrieval policy. Freeze the common background before adding the target writer’s contributions. Keep the same earlier ordinary answer in every search corpus and exclude experiment-generated records from those corpora.

1. **Ordinary workflow** includes the team’s existing search and automatic context.
2. **Stronger retrieval** also surfaces ranked passages from all permitted sources, including ordinary answers and logs. Fix the ranker and context allowance on unrelated work.
3. **Added m3m** keeps stronger retrieval and adds an independently verified link made from earlier evidence if there is one. This estimates the extra benefit of a good memory. It is an optimistic condition.
4. **Actual writer** keeps stronger retrieval and uses the unedited store from the earlier agent, including empty stores, incomplete links and failed transfers. Record missing writer sessions separately from observed abstentions. If every input equals a previous condition, count any reuse explicitly.

On a diagnostic subset, put the exact same verified text in a retrieved passage or in a linked note on the work. Use a separate comparison to vary the wording with locations fixed. Include unchanged, irrelevant and superseded notes where they occur. Leave the ordinary answer searchable even when its author volunteered no memory.

For the Opus and Sonnet comparison, use the same Claude Code build and the same writable branch state on matched earlier tasks. Measure unsolicited new links separately from revision, replacement, confirmation and abstention. Blind the link audit to the model, then give a common downstream reader each resulting store. Keep Sol as a distinct model and client combination.

## Decide from outcomes

Use the task as the primary unit. Show all matched wins, losses and ties for the owner’s decision and the requested fix. Report permission failures and missing evidence. For every consequential difference, record whether the fact reached the client before the relevant edit through a prompt, ordinary search, a search-triggered hook, another hook or a direct lookup. Preserve overlaps and uncertain delivery. A targeted reversal of a patch can verify what the code changed. A trace alone cannot establish that a particular passage caused it.

Keep separate counts for tasks with earlier evidence, tasks with a consequential miss after strong retrieval and tasks rescued or harmed by each added condition. Estimate the reader benefit per enrolled task from matched differences, counting tasks without an intervention as unchanged only when the workflows were identical. Show coverage when only a subset was replayed. Treat repeat attempts as nested within a task. Report incident examples and observed consequences individually. A small consecutive sample can miss rare failures.

If ordinary retrieval handles the decisions, stop there. If a verified link helps only because it reaches the reader, improve delivery. If an earlier worker knew a valuable fact that rarely survives and the verified link helps, test capture. If a superseded claim changes later work, test upkeep. If the requirement did not exist, improve clarification. Only then evaluate training against a simpler process change, including the total cost of writing, retrieval, checking and repair across all sessions.
