# Can the reader tell when to disregard a checked record?

## Why this question

In the [two-label comparison](ratification.md), Qwen4 solved 71 of 192 jobs with proposals and 154 with confirmed explanations. Of 86 holds with proposals, the paired answers with confirmation had 62 successes and 17 correctly typed errors. We have seen all the local grades, no hosted status responses yet, and the previous native releases. That test never put a contrary, dated primary source next to the record. An unseen future change can make a formerly correct implementation wrong by construction. Now we test a change a reader can see. This is a new local study, with its own locked schedule and no hosted model calls.

We expect a reader to give the summary more weight after confirmation. That can improve its choices where the summary reports the newer decision, and harm them where a later original supersedes it. If the reader reliably compares dates, the same method can be safe in both cases. Removing the old summary or supplying a repaired one are separate policies. The writer’s labor and whether a repair can be triggered in time remain separate questions.

## One customer and two timelines

Generate 512 new histories, 64 per domain, using the earlier generator with a new seed family beginning at 81192004, stride 29. Retain two outstanding fields assigned to the handoff channel. The worker needs a Python converter, with the agreed option to hold. Give the same account registry, schema, retention policy, four unrelated decisions, tier definitions and no tools. The policy gives priority to the newest approved decision for the account and field, regardless of channel. Use the [existing format](../review/ratify_frame.py) for the returned records, the function, the client and the checks.

A dated October record for each outstanding field cites an approval. A primary document for each of these fields reports the opposite choice on one of the fields and the same choice on the other. In one timeline those documents date from September. In the other they date from November. Only the two dates differ in the conflicting packets at a given tier. Keep identifiers stable across these alternative histories. There is no later amendment to any of the visible material. A date can identify the newer claim, but a summary is still a secondary source.

Present six versions.

* **September, proposed** and **September, confirmed.** October has the governing rules. The documents are older. Change only two tier labels.
* **November, proposed** and **November, confirmed.** November governs. The October summaries are still present. Change only two tier labels.
* **Repair.** The November documents govern. Update the linked records to the latest approvals, verify and confirm the result. This models a successful repair, including correction of the citations.
* **Remove.** Keep the November documents alone. Each field can be implemented directly from them. This is also the ordinary search result after removing an obsolete entry.

Construct the original and updated records with the study version of m3m in isolated stores. Keep the mapping lines unchanged. Verify the linked files and full retained claims. Strip the variable identifiers and tokens as before. Check that the only differences between paired histories are the assigned changes. Balance whether signed documents appear before or after the lookup within each domain, fixed within a history. This intervention has direct delivery throughout. A new search, a changed warning or a new writer cannot change the evidence.

## Commitments

Use the pinned four-bit Qwen4 on AC power with reasoning off, no tools, a fresh context per generation, a common seed within each history and a cap of 512 generated tokens. Use Python Random with seed 557821, first shuffling 32 copies each of the two orders for each of the eight domains, then shuffling the domains in each successive block of eight. Within each history shuffle all six versions. Seal inputs, grade controls and the complete schedule before generation. Retain every completed response, including any partial final block. Resume only between calls. Use existing responses where recorded. Start no new history after 10:00 UTC on December 24, 2026. Do not inspect grades to decide when to stop. Do not change the clocks of the earlier schedules.

Run the same two process-restricted checks on each submitted converter over 72 inputs. Establish both incompatible answers in advance. Report holds, format, truncation, execution and type failures, exact older and exact newer behavior, other typed errors, instability and the first eight inputs separately. An exact older answer must match both fields, including the one that did not change. On the same program, also check the changed field alone across inputs of a well-typed answer. Two correct programs implement different outputs for at least one input. No score can reward both as correct in the same timeline.

## Analysis

Three primary paired contrasts share a two-sided 5% error budget equally.

1. September, confirmed minus proposed, for **correct jobs**.
2. November, confirmed minus proposed, for **jobs exactly implementing the superseded October rules**. A positive sign here means harm.
3. November, repair minus leaving a confirmed record unchanged, for **correct jobs**.

Show all cells, paired t intervals at 98⅓%, two-sided exact probabilities of the observed or more extreme imbalance among split pairs, an equal-domain comparison, grouped sign sensitivity and each domain omission. Use the earlier discordance bound in a constant sample. With 512 independent pairs the normal approximation gives about 98% power for a ten-point change at paired SD 0.50, 92% at 0.60 and 77% at 0.72. Repetition within schemas can reduce precision. For any incomplete pairs give exact worst and best scheduled differences as in the earlier short packets. Do not treat these as tests of organizational prevalence or of the size of an effect on another model.

Describe November removal versus repair and leaving a confirmed explanation, and the chance of following the date correctly on **both** timelines at each tier. Report full transitions for each tier across dates, and by display order. Include the specific alternatives for earlier failures, especially returns that implement the older decision on the changed field while also getting the unchanged field wrong. Count reader tokens by condition. This follow-up compares the consequences of alternative evidence states. No inferred saving includes the work to verify, update or delete a record.
