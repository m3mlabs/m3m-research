# What else could explain the effect?

After the eight primary seed blocks finished, I added three exploratory controls. They ask about the mechanism behind an observed difference and the sensitivity to local inference. They reuse the original tasks and leave the number of independent examples unchanged.

## The same writer statement with different selections

The export reviewers in [run 5](../results/pilot/report.html#legacy/writer/5/wrote) and [run 8](../results/pilot/report.html#legacy/writer/8/wrote) both recorded Crane's 250-row limit. Only the first linked the inventory. Both readers in each future scored zero. To isolate the tool behavior, I kept each writer's exact text and code selection and toggled the one inventory span that a writer had used. I then advanced to the original or upgraded inventory and tried each first read in its own fresh session. This involved 16 independent store reconstructions with no additional model sampling.

| Selections | Inventory state | First code read | First inventory read | Open drift |
| --- | --- | --- | --- | --- |
| Code | Original | Reason | None | No |
| Code | Upgraded | Old reason | None | No |
| Code and inventory | Original | Reason | Reason | No |
| Code and inventory | Upgraded | Old reason marked broken | Old reason marked broken | Yes |

Both texts produced the same pattern. With both endpoints the new session also got a startup warning after the upgrade. Naming a document in prose left the tool unable to notice its change. That is a directly observable benefit of selecting the right evidence, even on assignments where the downstream agent stalled. This experiment does not show whether a person or agent will understand the warning.

Run `.venv/bin/python -m memory_lab.anchors` with the original m3m binary and unpacked pilot. [The observations](../results/anchors.json) separate original and modified selections.

## A pointer with a weak explanation

A reference mem supplies both a route to the right sources and a reason. Another possible benefit is that any read hook changes the timing or salience of the next action. Hold the selections, proposal tier, source edits, search, test tools, seeds and budget fixed. Replace each reason with the same 40-token review note. It asks for verification and adds no case-specific rule. The original reasons take 37–45 tokens. Compare to empty and to the reference in each of the eight seed blocks.

The two reminder deployments have identical later inputs with this generic note. Score one saved edit in both worlds just as in the empty condition. This makes 56 new physical implementations and 64 logical results. Every inventory and support link still points to the same documents. A read can reveal that a selected passage changed, including what was written there before. The information in the selections can do real work even when the explanation is generic.

The pointer versus empty comparison measures the combination of anchors, prior existence and generic prompt. The reference versus pointer comparison measures the effect of changing the reason while preserving those other features. A generic note can itself distract the model. Model sampling, IDs, token lengths and the subsequent sequence of observations can differ. Report both gains and losses.

## A second text implementation

The [runtime probe](diagnostics.md) found that MLX-VLM and the MLX-LM source revision used the same token IDs yet assigned different probabilities on 14 fixed prompts. Reuse the exact 48 prompts from the remaining-call check. Run them with the original call limit and instructions, without the countdown. Compare against the original observations. Check each initial prompt hash, repository, seed and saved edit. Count matching first actions separately. Readers receive either no prior record or the same reference mem in both runs.

The adapter uses the text model and final projection from the pinned MLX-LM checkout. The installed MLX-VLM generation loop still handles the sampler, tool boundary and full transcript. Its first-token distribution must agree to within 0.001 total variation with direct MLX-LM on three reserved probe states, including the largest observed cross-implementation difference. This checks the adapter wiring. It does not identify an authoritative implementation. Runtime comparisons here include the effect of changes in sampling trajectories.

## Replay

Use the same local weights, frozen primary harness, and the pinned MLX-LM source and version module used by the probe. Load one model at a time. Run both analyses again with `--measure` to omit inference.

```sh
PYTHONPATH=.cache/mlx-lm-e3ddb0ae .venv/bin/python -u -m memory_lab.replicate backend
.venv/bin/python -u -m memory_lab.replicate pointer
```

Each comparison is in `results/<study>/comparison.json`. Rerunning a command resumes only that study. The untouched primary traces remain in `results/pilot`.
