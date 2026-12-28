# Transfer to an actual repository

This follow-up checks whether a model can use a historical relationship in a repository larger than its input budget. The coding screen, this review task and any subsequent runtime checks have separate results. This case was chosen for an inspectable temporal dependency before the local rollout. The source narrative overlaps the diagnostics fixture. It is one transfer example with no claim to be an independent test set.

## Material available to the model

The source archive is reconstructed locally from the first-parent history of the m3m source. Only regular text files under `src`, `crates`, `docs` and `tests` with the listed suffixes enter the archive. A read is limited to a range of up to 32 lines. Search can find text and filenames, constrained by a path prefix. m3m receives actual read ranges. The current checkout, personal configuration, existing m3m store and future Git objects are excluded.

Start at `be86c138`, before the release under review. The builder looks backward through up to 400 changes to these paths. It takes one surviving, distinctive addition per qualifying commit and matches the terminology of its old commit message. Each of 96 records links that span to a local historical text record and carries an excerpt of the message. Those same excerpts are searchable. This bootstraps background material and drift without using future facts. These are heuristically linked historical records with no guarantee of relevance or independent review. They are excluded from measures of the writer's skill.

Apply the workspace-reporting change at `8d982606` and add its release note. This is the first agent's world. Ask it to check that change against the source. Preserve any additional proposed mems. The writer never sees the future request. The later snapshot at `f886b166` incorporates 13 first-parent commits, including changes to doctor and the setup design. Their intervening release notes enter the search corpus. The builder advances directly to that snapshot. The history changes between sessions without an agent working on each intermediate commit.

The later role reviews one of two proposed Rust patches. Each adds a locally computed release row. One changes a list shared with setup. The other changes only the local list in the standalone command. A reader that always warns, or always approves, gets only one right. The requirement is narrowly about scope. No generated Rust is executed.

## Conditions and analysis

Four fixed seed blocks. In each, one reviewer and eight subsequent reviews use new conversations and independent private stores. Equivalent actual and background inputs share a replay. Give the reader the same seed across both patches and all four handoffs. Randomize order within the block. Use low effort and the same full-prompt backend as the screen. Show the remaining calls after each group of tool results in all variants and keep the request within eight calls and 3,500 generated tokens. The remaining-call notice differs from the coding screen. It was added after frequent early budget stops. The two experiments cannot isolate its effect.

- **Background** retains the 96 older records.
- **Actual** adds only the earlier reviewer's real records, including the possibility of none.
- **Reference** adds one proposed hand-authored explanation with precise review-time anchors. Check that it can be retrieved after the repository update.
- **Inline** includes that explanation in the opening prompt with background records still present.

The primary check is a correct leading PASS or BLOCK verdict on **both** patches from the same seed. Report verdicts separately for the two patches, missing answers, delivered records, direct source hits, turns, costs and any spurious blocks. Review the text behind the verdicts. A grounded block should identify the shared check list, explain the loss of the final workspace line in setup, cite supporting source lines, and propose adding the row only for doctor. A grounded approval should locate the change in the standalone path and show why setup remains untouched. A correct word alone can be lucky. Literal evidence markers count exact observed passages and will miss paraphrases and partial snippets. An inline hint bypasses retrieval.

## Run and review

Run these commands from the study checkout after the primary run releases the GPU. Keep detailed traces private. They contain local historical source excerpts.

```sh
.venv/bin/python -u -m memory_lab.historical ../m3m
.venv/bin/python -m memory_lab.transfer results/history
```

Review the answers in `results/history/blind.json` against the historical checkout at `f886b166`. It includes the patch variant with each distinct nonempty response and suppresses the arm, seed and grade. The response itself may reveal what information the agent saw. Mark `supported` and give a brief `note` for every entry in a copy of `blank.json`. Check citations and explanations against the criteria above. Use `.venv/bin/python -m memory_lab.transfer results/history --labels results/history/labels.json` to join the labels and write the paired summary.
