# Checks prompted by the initial rollouts

These checks are exploratory. I added them after observing frequent tool-budget stops in the first seed block. The primary measurements and the stored inputs remain unchanged.

## Does the remaining-call count matter?

The initial screen states the budget up front. The model sometimes spends all of it on parallel file reads. This can yield a zero reward before a model gets to edit, even with a useful memory. To isolate one small harness change, add the number of calls left to the last tool result of each batch. At zero, explicitly request the final answer. Keep the commands, model, temperature, seeds, prompts, maximum calls, token limits, code and memory content the same. A countdown adds tokens and can itself affect salience.

Use both final seed blocks, indices 6 and 7, selected before running those blocks. Include every distinct standard writer prompt, every distinct empty implementation prompt (score the reminder pair once as hosted), and all eight reference implementation prompts. There are 48 matched sessions in total, with no selection on success. A reference handoff is stable across both variants. Feeding newly sampled writer text to a reader would confound that comparison.

Run `.venv/bin/python -u -m memory_lab.budget` after the original screen. Check opening prompt hashes, first calls, final responses, saved edits, behavioral passes, submitted passes, writes, costs and both directions of change. The first tool results can contain randomized m3m handles. Matched seeds do not eliminate all variation. Sample size limits this to a diagnostic. A large effect favors testing inexpensive harness improvements before training. A decrease in tool stops can coexist with unchanged quality.

## Does another runtime agree?

The [model conversion](https://huggingface.co/mlx-community/Qwen4-35B-A3B-4bit) points at [MLX-LM pull request 2141](https://github.com/ml-explore/mlx-lm/pull/2141). Compare the pilot engine with that source revision using the same weight files in two successive processes. Install revision `e3ddb0ae8692f87b9be319845b59aba692bbd373` into a separate target or package source path. The local probe uses that checkout with only the build-time version module supplied from the revision string. Model repository Python is disabled.

For each of the seven distinct empty reader requests, take the opening prompt and a scripted read of its implementation. Hash the token IDs and require them to match across implementations. Compare the first-token probabilities on those 14 states using a direct full forward pass and a separate incremental evaluation of the final eight tokens. Report median and maximum total variation and the number of matching top choices. These are fixed diagnostic inputs. They omit the editing trajectories and cannot establish runtime equivalence or identify which backend is more faithful.

```sh
.venv/bin/python -u -m memory_lab.probe vlm
PYTHONPATH=/path/to/pinned/mlx-lm .venv/bin/python -u -m memory_lab.probe lm
.venv/bin/python -m memory_lab.probe compare
```

## What to preserve in a cost comparison

The per-session CSV reports model time including tools, input across turns, actual prefill, output, stop reason and task checks. The evidence report separates the two artificial deployment cases, the other six maintenance scenarios, the five scenarios with searchable evidence, and the control. The five are a subset of the six. Treat the two receiver futures as related. Cost per pass divides all attempt costs by all passes within a group. It is undefined if nothing passes. It includes failed attempts but does not price human rework.

Use paired reader changes for the immediate effect of the handoff. Account separately for the standard and tools-only reviews. Those arms also differ in instructions, and either can write, so their difference does not identify the marginal cost of one correct write. Include upkeep, future reuse frequency and failures before estimating returns on training.
