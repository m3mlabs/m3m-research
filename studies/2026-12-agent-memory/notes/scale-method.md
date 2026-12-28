# How to verify the larger study design

[Study questions](scale.md) · [Interactive planner](../results/scale.html) · [Historical inventory](../results/scale-pool.json) · [Power grid](../results/scale-power.json)

## What was measured

We scanned the cached public first-parent histories of attrs, Black, Click, Django, Flask, pytest and pytest-xdist. The [scanner](../scale_lab/pool.py) pins the exact tips and package paths. The [candidate ledger](../results/scale-pool.csv) contains one row per change touching a production Python file, including the parent for a potential reader checkout. Keep this ledger with the evaluator. Its future paths and commits would leak the solution to a participant.

| Window | Changes | Test file changed | Edited a prior line | Three steps | Three steps with tests |
| --- | ---: | ---: | ---: | ---: | ---: |
| July 2025 through September 2026 | 1,136 | 773 | 393 | 112 | 85 |
| 2021 through 2023 | 2,941 | 1,863 | 1,263 | 503 | 311 |
| Set aside | 1,180 | 797 | 410 | 118 | 75 |

The screen uses UTC commit times. It looks back into 2019 to give earlier cases time to accumulate history. It sets aside January 2024 through June 2025 and known case revisions from the historical pilot. Older and recent cases are separate pools. Audit overlap with all prior studies, related decisions, public training exposure and feasibility before designating held-out work. No subsequent task has been admitted solely from this inventory.

A test file is a Python path under `tests/` or `testing/` matching the naming rule in the scanner. A test change can be cosmetic, downstream of the decision or unavailable in the parent. The screen neither executes these tests nor asserts they measure an important behavior.

### How to read a witness

- **Prior line.** A reader change C removes or replaces a nonblank line introduced by B 7–365 days earlier. The witness path and `line` locate the B line in C’s first parent. We use zero-context diffs, advance positions through intervening edits and treat renames as deletion and addition.
- **Three steps.** The B line came from a hunk replacing a nonblank line from A, again 7–365 days earlier. The `older` commit is A. Look at `old_line` in B’s first parent. When several lines qualify we retain one deterministic example, preferring a three-step witness and then the more recent prior commit. One hunk can mix independent edits.
- **Other signals.** Reused issue numbers and apparent commit references can point beyond overlapping files. They are leads, never labels. A change without an overlap can still depend on an earlier decision. Keep such cases in the ordinary sample.
- **Shared histories.** Connect changes transitively when their selected A, B or C commits overlap within a period. This gives 796 groups for 1,136 recent candidates, with 51 containing at least one three-step example. A [single Django reformat](https://github.com/django/django/commit/9c19aff7c7561e3a82978a272ecdaad40dda5c00) appears in 229 earlier-window witness chains. The rule can join unrelated decisions and split a real dependency. This is a sensitivity check. Group by adjudicated rule, request and organization for inference.

The [independent audit](../scale_lab/audit.py) rechecked all 2,508 distinct earlier line references with `git blame --first-parent --no-follow`. That verifies line ancestry under the same path convention. The inventory cannot tell how often a fact was necessary, current, secret, captured or helpful.

## How the planner works

For one intervention compared with its control, let `w` and `l` denote probabilities of a win and a loss. The target difference is `g = w − l` and the probability that outcomes differ is `d = w + l`. Given `n` independent task pairs, the number of differing pairs `m` follows a binomial distribution with parameters `n, d`. Among those, the conditional win probability is `(d + g) / (2d)`. Under equality it is one half.

For each `m` the [calculator](../scale_lab/power.py) evaluates both tails of the exact paired binomial test and averages power over the distribution of `m`. The calculation follows the enumeration approach in the [NCSS treatment of the McNemar test](https://www.ncss.com/wp-content/themes/ncss/pdf/Procedures/PASS/Tests_for_Two_Correlated_Proportions-McNemar_Test.pdf#page=3). Divide a 5% family error budget across the four primary comparisons. Each test uses 1.25% total and 0.625% in each tail. Tests of extra delivery routes, model effects and interactions are exploratory unless given their own error budget. The [check](../tests/test_scale_power.py) enumerates individual win, loss and tie counts independently for small samples.

The displayed target rounds up to a tested grid size with at least 80% power at that and every larger displayed size. The figures are per contrast. An 80% chance for each test does not imply an 80% chance of detecting all four effects together. Power here means the chance of rejecting equality if the assumed gain were real. It is different from estimating how likely an effect is or proving that it exceeds a minimum profitable gain.

### Move from the grid to the actual design

1. Freeze the target population, an economically meaningful net gain and a maximum spend before collecting reader outcomes. Decide what consequence justifies a separate analysis. Freeze criteria for capture, visible current notes and affected prior records before using them to draw extra cases.
2. Measure the number of eligible decisions, access and grading exclusions, sampling weights, overlap, and the pooled rate of different outcomes in a blinded first batch. Track whether the requested behavior is at the floor or ceiling separately from the omitted constraint. Keep easy and hard tasks in the ordinary panel.
3. Simulate future samples with the actual team, project and decision sizes, within-group dependence, plausible gains and losses and the planned missing-data rule. Include the enrollment adjustment itself in simulations. Check false positive rates under no effect, sensitivity at the target effect and the width of the estimated interval. Use a fixed final analysis or a prespecified sequential design. Predeclare how many groups and exclusions would make a claim inconclusive.
4. For ordinary work, estimate the paired difference using the registered inclusion weights. For the eligible samples, estimate each stage effect separately with its sampling weights. Resample at the highest independent sampling unit, keeping both conditions and all repeats together. If too few organizations are available, report results for the observed organizations and avoid broad claims. Show matched wins, losses, ties, absolute differences, intervals, harms and the result with each large organization removed.

## What the workload estimate includes

The ordinary comparison uses two reader sessions for each of 1,000 tasks. Each of three stage comparisons adds a second version on 300 eligible tasks. If all controls are shared with ordinary runs, that adds 900 sessions. If all stage pairs are on new tasks, that adds 1,800. These are nominal assignments before merging identical conditions. Share results only if the assignment, store, client, prompt and randomization plan permit it. Record the physical session once.

The planner multiplies this range by per-client medians from the [seven matched coding tasks](../results/logs-capture.csv). These are old client-reported token volumes. The input count includes cached reads. Multiplying medians is a planning illustration. It gives neither expected expenditure nor a subscription limit. Price the actual mix of uncached input, cached reads, cache writes and output when a deployment environment is chosen. Count writing, maintenance, extra controls, retries and human grading separately.

## Reproduce locally

Use the research checkout’s existing environment. NumPy and SciPy are already pinned in [the environment manifest](../requirements-macos.txt). No new installation is needed on this Mac. The first two commands use the public mirrors under `.cache/public`. The last three work from committed evidence.

```sh
.venv/bin/python -B -m scale_lab.pool --verify
.venv/bin/python -B -m scale_lab.audit
.venv/bin/python -B -m scale_lab.power --verify
.venv/bin/python -B -m scale_lab.design --verify
.venv/bin/python -B -m unittest discover -s tests -p 'test_scale*.py'
```

These commands use no client, network, service or model. All results stay on the private experiment branch.
