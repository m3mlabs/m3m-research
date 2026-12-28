# From a saturation screen to a training experiment

The first question for training is which decision is failing. An empty handoff can come from missing the original evidence, failing to notice its future value, a bad command, an unanswered request or a genuinely trivial task. A failed implementation can come from the reader never getting the reason, getting it too late, following an obsolete reason or running out of calls before writing code. Keep the chain visible.

## Choose histories before choosing answers

Use first-parent repository history to draw a calendar sample of maintenance work. For each earlier task, freeze the files, public tests, issue versions, decisions and operational records as of that time. Give the reviewer only those materials. Retain the untouched projects, the mundane work and the handoffs where nobody saved anything. After a fixed horizon, have a separate curator identify downstream tasks where an earlier constraint matters. Use later changes to find tests and dependencies, never to write the earlier claim. Include cross-file dependencies, which edits to the same file will miss.

On this machine the following command rebuilds the local sample at a pinned revision. Its output is for evaluators only.

```sh
.venv/bin/python -m memory_lab.overlap ../m3m results/candidates.json
```

At `f169a922`, 100 earlier commits each have a full 20-commit follow-up. Of 37 touching Rust in `src/` or `crates/`, 32 had another edit to a shared file. Of those, 26 had at least one such edit from another issue. A first-parent blame on the later change’s parent distinguishes three levels. Direct means a changed or removed line was attributed to the earlier commit. Nearby means such a line was in the three surrounding lines but none was edited directly. An insertion uses the three lines on either side.

| Strongest shared evidence | Cross-issue pairs | Distinct earlier commits by strongest match |
| --- | ---: | ---: |
| Direct | 21 | 8 |
| Nearby | 8 | 3 |
| Same file only | 55 | 15 |
| Total | 84 | 26 |

These are candidates. Many belong to one migration. Two issue numbers can cover one purpose, and changing a line can be mechanical. For example, one diagnostic change has a direct match with another issue after 13 intervening commits, the basis for the [historical transfer check](transfer.md). A later permission change revisits three setup lines introduced for an earlier issue. Include both easy and difficult leads. Randomly inspect some non-matches to estimate missed dependencies. Split by connected change family, project and time before generating variants. Never put related siblings on opposite sides of the split.

## Make memory compete for attention alongside search

Use ordinary engineering work as the unit. An agent reviews an incident, another makes an unrelated release, a third fixes a regression and a fourth revisits the integration after a contract update. The world persists across a team, with a fresh conversation and scoped permissions for each role. Preserve normal code, tests, commits and Markdown in all arms. A controlled handoff holds the code and documents fixed. A second, end-to-end assignment allows agents to improve those artifacts too. Randomize the latter at the team-history level to avoid contamination.

Bootstrap the background from earlier issue discussions, commit explanations and contemporaneous reviews. Keep the source text searchable. Mark automatic links as proposed and retain their dates and provenance. Audit a sample for topicality. Use separate worlds for a blank store, naturally accumulated history and a human-checked reference set. Independently vary total size, the number of directly competing claims per selection, supersession, file movement and the chance of an easy rediscovery. A large irrelevant archive alone does not test retrieval overload.

[Era by Eon](https://www.eon.io/era) can supply linked simulated tickets, customer records and conversations. Use one company per split, archive versioned snapshots or immutable exports, and expose only records dated at or before the agent's turn. Keep source IDs, author roles, timestamps and versions. For a file-only run, render those records into stable local passages with their source IDs. The coding repository, compatibility contracts and hidden execution tests remain our responsibility. The pilot used local fixtures and Git history. No project data was sent to Era.

## Identify the missing fact

For each held-out task, define the smallest checkable rule, its validity interval, acceptable supporting spans and the behavior it constrains. Label whether the fact is in the opening context, visible on an ordinary source read, searchable elsewhere, absent from the reader's sources, contradicted by a newer source or unnecessary. Test incoming context and the exact sequence of returned observations. Record the first full reason, its channel, its age, a verification against current sources, the first relevant edit and the final behavior. A mention in the final answer is weak evidence of use.

Fork the same historical state before the reader acts. Use the actual store, the same store with just the relevant claim removed, a matched irrelevant record, a checked reference through m3m and an inline diagnostic. Preserve other mems, tests, search, corpus, seeds and budgets. A redundant memory may save work while leaving accuracy unchanged. Report retrieval cost and both gains and harms, including cases where stale information changed the patch. Test maintenance by comparing a still-valid rule, a moved anchor and a superseded rule. Verify the state a subsequent agent actually receives. Reward a justified decision to leave a disputed mem open.

## Where to spend training compute

1. Fix tool affordances and censoring first. Measure topic discovery, useful writes per opportunity, redundant links per routine task, grounded coverage, accepted tool calls, source checks, saved and submitted passes, and new unresolved drift separately. Treat a count of links as a diagnostic. Paying for each link teaches bloat.
2. Build short, independently checked demonstrations of good links, deliberate non-writes, missing-evidence decisions and correct repairs. Mask environment outputs from training loss. Preserve natural negatives. Start with a small adapter and held-out evaluation on unchanged tools. The local runner demonstrates inference fit only.
3. For writer credit, freeze a reader policy. Compare the same future jobs with and without a candidate record. Estimate the incremental value over several future assignments, including unrelated work, maintenance and negative transfer. Do not reward hindsight leakage. For a reader update, freeze the exact inherited state. Randomize reader seeds independently of writer seeds in a crossed design. Swapping both policies at once makes attribution hard.
4. Use [preference training](https://huggingface.co/docs/trl/en/dpo_trainer) for audited choices at identical prefixes. Consider [group-relative policy optimization](https://huggingface.co/docs/trl/en/grpo_trainer) where repeated rollouts from a fixed state reliably produce different verifiable rewards. With binary scores, a group with identical outcomes provides no relative ranking. An aggregate 50% success rate across easy and impossible tasks can yield zero such groups. Use fresh histories to assess improvement. The pilot contains observations and token counts, not the full on-policy log probabilities needed for an RL update.
5. Run broader sampling and updates on spot instances only after measuring peak training allocation with the target runtime. Pin tokenizer, template, quantization and effort. Check parity on shared prompts, store rollout IDs and checkpoint the adapter, optimizer, RNG and dataset position so interrupted work can resume. Keep the model frozen during each collection batch.

Compare cost per accepted change at equal correctness and regression limits. For a sequence, sum all review, retrieval, reasoning, edits, test time, upkeep, retry and failure costs. Divide by accepted changes. Subtract this figure for a trained arm from its paired baseline and charge amortized training costs. Report per-history differences with uncertainty by resampling whole histories. Estimate deployment savings only after weighting by the measured mix of tasks and the observed length of reuse. The reference arm estimates a controlled opportunity under these conditions. It does not predict a fine-tune's return.
