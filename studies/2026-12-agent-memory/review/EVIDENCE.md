# Following a decision from a dated source to later work

For the complete 2,083 historical references, the test of which source a reviewer opens first and the comparison of when to write, continue to the [later comparisons](EXTENDED.md) and [operator instructions](FOLLOWUP.md). The 768 cases below are the first sample from that history.

These checks complement the [study guide](README.md), the [replay guide](REPLAY.md) and the [supplement](SUPPLEMENT.md). Run the commands at the root of the extracted copy. The commands under `review/` read the derived data using only the standard library. The later operator instructions require a separate environment and the original inputs.

## A receipt, a claim and a working implementation

Use the Handoffs view to choose a December release with a writer and reader. Check which claims actually travelled with the store and what the reader saw. For a case with an extra file, check the parallel file record. The following commands cover three specific questions about the same handoffs.

```sh
python3 -B review/identifiers.py
python3 -B review/account_check.py
python3 -B review/unused.py
```

* Did a decision number appear in the tool results, the reply or the program? The [identifier audit](../paper/identifiers.md) follows July and October references separately. Use `paper/continuity-marker-fields.csv` for the store handoff and `paper/merge-marker-fields.csv` for the file comparison. A number alone can be a citation without an explanation.
* Was the number even for this customer? Join `paper/account-artifacts.csv` to `paper/account-references.csv` and inspect the [reading rule](../paper/account-check.md) for warnings against using another customer’s decision. Only the nonlocal references required a judgment.
* Could the worker describe the right solution but still withhold the edit? The [counterfactual edits](../paper/unused.md) are interventions made after reading failed results. Read `paper/unused-readings.tsv`, `paper/unused-edits.jsonl` and `paper/unused-verdicts.csv` together. The original program retains its original grade. Rerunning that particular edit intervention requires private submissions. No extra model interpretations of those programs are included.

## Did the same worker configuration get the same result twice?

Use Releases and the comparison after expiry. Filter to Opus jobs where the outcome changed on repeat. Choose `r186` and expand the comparison of the linked runs. Both readers saw the rules. Both asked for verification.

```sh
python3 -B review/recurrence.py
```

This retrospective check joins the original release to the [comments comparison](../paper/same-information.md) by history. The linked prompt, initial hits, software for recording decisions and explanations match. The later Git history has an extra empty commit. `paper/recurrence-receipts.jsonl` uses the complete text of each explanation for both sessions. The code checks the receipts against the original data, including one clipped duplicate on `r087`. `paper/recurrence.csv` records who received a rule, the outcome and the reply category. Only the 32 jobs with Opus in both linked sessions count as near repeats. `paper_lab.recurrence --root ..` can re-extract those receipts from the private interactions.

## Acting on a check

The [label study](../paper/ratification.md) uses new synthetic histories. In the explorer, open Handoffs and choose the comparison of status labels. Pick `v000` to see Verity’s two product decisions. The interactive view can change the hidden answer without changing the worker’s input. Its second world is a rescore of the same response.

```sh
python3 -B review/ratification.py --only plan
python3 -B review/ratification.py
```

The first command reconstructs the account seeds and the pair order. It checks the display difference, mappings and structure of the answer keys for each history, plus controls for one history per domain. In `paper/ratify-packets.jsonl` the two lookup strings have variable identifiers and revision tokens removed. The date and number of each customer approval remain. The packet builder is in `review/ratify_frame.py`. The dictionary for the two outstanding fields is in `paper/ratify-checks.jsonl`. The other four fields are outside the submission.

The second command reads the behavioral responses in the `ratify-*-evidence.jsonl` files. It matches each response to the specific input before recomputing the grading table and contrasts. `resolved` scores the rule effective when the record was checked. `delayed` scores the same program after changing one outstanding rule. `wrong` and `future_wrong` require well-typed, repeatable output and at least one incorrect result. The two digits in a paired cell give the proposed and then confirmed outcomes. For the separate controls they give missing and then original evidence. The missing-response range uses the entire assigned schedule. A hold or malformed response is an observed failure to complete the work.

## Can past returns teach a writer where to attach a record?

In History, open the comparison of locations. The filters for gains and losses from fitted placement compare the same location menus with the original Qwen4 choice. Each observation is an earlier release paired with a later assignment. A single placement can affect several pairs.

```sh
python3 -B review/site_choices.py
python3 -B review/site_reach.py
python3 -B review/site_transfer.py
```

The first two checks reconstruct the [location grid](../paper/site-choice.md). The third fits the [exploratory ranking rules](../paper/learning-sites.md) using only feedback from earlier integrations. The main comparison excludes the target GitHub owner. The `any` variants allow its earlier work. A menu can have no training examples. It then uses the first location in file order.

Use `paper/site-fitted.csv` to inspect every choice. The site indices are zero-based in source order. The displayed order in the explorer follows the shuffled menu. `paper/site-training.jsonl` gives the dates, training sizes, membership digests, coefficients and scores. Check `paper/site-groups.csv` for project comparisons and `paper/site-refits.csv` for the effect of removing one owner from both learning and scoring. With the operator environment, `python3 -B -m paper_lab.check_site_fits` rebuilds all training memberships from the time and lookup ledgers and checks the fitted scores by augmented least squares in NumPy. The weights of the language model are unchanged.

## Which historical change is relevant?

Open History, then What developers cited. The public source links for each assessed pair come from `paper/citation-readings.csv`. The display gives one candidate from each of 768 sampled later changes. The unselected candidate pairs are also in the archive. Always join by the two revisions, using the project as an additional check. Some later changes cite many sources. Some earlier changes have several later uses.

```sh
python3 -B review/citation_frame.py
python3 -B review/citation_labels.py
python3 -B review/cited_claims.py
python3 -B review/claim_evidence.py --without-store
python3 -B review/claim_evidence.py
```

1. The [sampling protocol](../paper/returns.md) gives the reference rules for the five-year window. The frame file records ordered first-parent events, marker candidates and title numbers. The verifier reconstructs the links and selection from these markers. It cannot check a missed mention without the original messages.
2. The [reading guide](../paper/return-reading.md) treats incorrect number matches and direct reversals separately. The first letter in `grade` gives the relationship. The next two bits identify an earlier rationale or objective and a later consequence. Read `paper/returns/initial-*.tsv` and the shuffled `again-*.tsv` independently. The file suffix is the first reading number in that batch.
3. The [isolated claim reading](../paper/cited-claims.md) takes one earlier point per distinct source, where possible. The code maps 421 earlier changes to 471 occurrences including reversals. For an example, case 482 concerns the Vyper optimizer. Use its `origin` and `fate` numbers in `paper/cited-claims.csv` to find the two readings. The line numbers are relative to the cleaned messages. They need not match an online Git viewer.
4. The two runs of `claim_evidence.py` check `cited-substitution.csv` and `cited-access.csv`. In the first, compare the code and Git columns for the statement in that case. In the second, follow the earlier pointer into the review. The same assessor saw the underlying messages at multiple stages. A separate assessment should work from a new copy with judgments, later evidence and method results hidden until their respective stages.

## Could a reviewer find it?

```sh
python3 -B review/citation_history.py
python3 -B review/citation_search.py
python3 -B review/citation_store.py --screen
python3 -B review/citation_store.py
python3 -B review/citation_routes.py
python3 -B review/citation_patches.py
```

These reconstruct the [ordinary search lists and earlier pointer returns](../paper/return-routes.md), then the [patch sensitivity](../paper/patch-search.md). The inputs at review are the later accepted edit and the earlier history. Every score excludes the later message. That message is part of the answer key. There is no inference call. This task gives a reviewer much more information than a worker about to begin an assignment.

* `paper/citation-git.csv` gives counts of shared paths, line attribution ranks, other search ranks and reading burden. Rank one is first. Zero means no observed match. Within-file rank is the best position in any one history. The top five of each touched file can include more than five changes.
* `paper/citation-routes.csv` adds registration, the review signal and the pending queue. An unknown observation can be a technical limit. A checked observation without a warning is different. A fresh warning means that the earlier revision had no pending drift at the parent. A pending warning is neither a statement of obsolescence nor a new return.
* `paper/citation-patch-ranks.csv` adds searches of earlier patch text. `four` combines four ranked lists. `first` reserves their respective first results in order, deduplicates and fills from the four-way list. A suffix of `_up` prioritizes fresh returns. A suffix of `_plus` adds all fresh returns to five items. Count items once per later change when estimating the amount to read. In the tables with all pairs, one list can recover multiple cited revisions.
* The patch index stores a length and digest per revision. Each candidate query term has a position in spelling order, a hash, a count and a document frequency in the previous prefix. The scorer recomputes term selection and the rank from those counts. We supply postings through the last prefix that uses each selected term. Unselected counts, spelling order and exact tokenization require the mirrors for independent verification. Neither index contains the original messages or patch text.

## Recreating the external inputs

Use the isolated environment in the [replay guide](REPLAY.md) and a new writable copy with a fresh private parent directory. In all commands below, `..` is that parent. A new run requires the pinned bare mirrors, Git, the study checkout for m3m 0.1.2 and its binary, and the operator dependencies. The operator scripts validate digests. A rebuild with a different digest is a separate reproduction. Record the change in that copy. Keep `HOME`, `XDG_DATA_HOME` and `M3M_STORE` in disposable directories whenever using the development binary. Never run the external checkout’s project code for the historical citation comparison.

```sh
python3 -B -m paper_lab.backrefs --root ..
python3 -B -m paper_lab.citation_history --root ..
python3 -B -m paper_lab.citation_search --root ..
python3 -B -m paper_lab.citation_review screen --root ..
python3 -B -m paper_lab.citation_review review --root ..
python3 -B -m paper_lab.claim_evidence create --root ..
python3 -B -m paper_lab.citation_patches --root ..
```

These commands regenerate material with the existing judgments held fixed. They check or write files in the copy and cache intermediate work in `../backrefs`. The two reading files containing earlier and later messages and code excerpts stay in that private directory. For independent substitution judgments, `python3 -B -m paper_lab.claim_evidence code --root .. --start 1 --count 3` shows the first three local code views. Substitute `git` for `code` only after finishing the first reading. Reconstructing the full process with new judgments also requires updating the counts and case-specific checks in the analysis code. A changed judgment can move a case into or out of a later reading stage.

For the label comparison the setup modules are `paper_lab.ratification prepare --root .. --model M` and `paper_lab.ratify_trials prepare --root ..`. Invoke each with `python3 -B -m` as above. The first uses the local checkpoint at `M` to verify the inputs and tokenize the packets. The second runs the controls. The original launchers record the study’s own dates and resource guards. For a separate collection use a new schedule record and your own authorized model access. Do not relax a guard to append responses to the original study. The grading driver `paper_lab.ratify_trials` reads private receipts and runs submitted code in restricted processes. Offline verification never executes a supplied program.
