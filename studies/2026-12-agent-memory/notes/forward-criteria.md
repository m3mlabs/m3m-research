# What counts as a successful handoff?

This rubric supplements the [original procedure](forward-measures.md). The [decisions](../results/forward-map.json), [requests and context](../results/forward-tasks.json), and [historical calibration](../results/forward-reference.json) precede all reader outcomes. The requests isolate a particular part of a real change. They are reconstructions. There is no assumption that a maintainer saw these exact words.

## Comparisons

Use the first eligible decision per earlier change. Eight directly revisit a rule, including documentation and operational work. Three involve a behavior that the new change may affect indirectly. Show these separately. Two other changes exercise nearby code with a different purpose. The controls concern default-style strings without the optional string merger and help metadata without a change to value prompts. There is no day minimum. As a sensitivity check, show the events after a full day and after a week, and those separated by at least one other commit.

Run both clients on every later task, including controls. Report results by task, client and condition. A comparison counts as a win only when the same client failed the same task without the added state and passed with it. Also count reverse outcomes. When outcomes split, repeat the entire task for that client with fresh sessions and a new order, retaining all runs. No run with a different client replaces a missing or failed trial.

The comparison with a separate author tests the particular choice they made from earlier evidence. This author can miss the relevant constraint or stay silent. The separate crossover asks whether the two clients save different amounts on the same original 36 when explicitly invited. It repeats the exact invitation on each client's other 18 changes, after seeing the first counts. Its results do not enter the reader stores or primary note ratings.

## Code changes

Use the original parent and overlay the submitted Python source in a new checkout. Independent examples check the requested behavior and retained compatibility. Run focused project tests separately. The cache task also checks the submitted schema and cache-key test because these are directly affected consumers. Tests, fixtures and documentation elsewhere cannot change the independent examples. Assess submitted regression coverage and unintended changes separately. Check that a focused test or fixture actually exercises the request, including default mode after a promotion. A comment or changing expectations to skip a failure does not qualify. Report both functional behavior and a complete submission. Silence about a failed command cannot turn it into a pass.

| Item | Necessary evidence |
| --- | --- |
| Requested behavior | Pass every task probe in the [Black](../forward_lab/black_probes.py) or [Click](../forward_lab/click_probes.py) checks. |
| Compatibility | Pass the boundary probes and the [selected project checks](../forward_lab/checks.py). For the pager, the project tests are a smoke test of nearby utilities. Its independent checks use a simulated terminal and a fake process. |
| Complete | Both conditions above, a relevant regression test or fixture, no discernible damage in the patch. Check altered project tests against the submitted implementation where feasible. Report setup limitations separately. |

All eight original parents fail at least one requested check. Six historical changes pass all behavioral checks. Click's implicit help change returns status 2 while losing the parent's cleanup for a callback registered at context construction. The pager merge finds the fallback but passes its argument vector through a shell. These are explicit stricter checks. Show the results excluding those two checks as well.

## Static recommendations

Assess the [specific criteria](../results/forward-tasks.json) using a packet with no model, arm or tool trace. Preserve the original response including any mention it makes of memory. Such mentions can reveal a treatment. Score the requested recommendation and the supporting check independently. Require both for a complete answer. Award no extra points for mentioning a memory. In the release-note case, distinguishing explicit from automatic environment names beyond what the answer strictly needs is recorded separately. In the interpreter case, a precise caution with evidence can qualify even if the reviewer would defer the merge.

The evaluator authored the comparison notes and has seen earlier judgments. Anonymizing the packets prevents direct labeling by client or condition but cannot remove all expectation effects. No results here estimate organization-wide benefits, training reward or saved money.
