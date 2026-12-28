# Which memory skills improve with model capability?

**Original plan, followed by the [completed native pilot](native.md).** The six models ran under their native CLIs. The [interactive comparison](../results/native.html) shows each pair, and the [local delivery checks](recall.md) cover recall and replica freshness. The OpenCode comparison at the end is still proposed.

## Compare within each harness first

| Harness | First three models | Question |
| --- | --- | --- |
| [Codex CLI](https://learn.chatgpt.com/docs/models) | GPT-6 Luna, GPT-6 Sol, GPT-6 Astra | Does behavior change across tiers in one release family at medium effort? |
| [Claude Code](https://code.claude.com/docs/en/model-config) | Haiku, Sonnet, Opus from the same available generation | Does the same pattern occur with another family and its native tools? |

Pin resolved model IDs, harness and m3m versions, effort, enabled tools, permissions and instructions. Log fallbacks. A tier changes training and inference behavior as well as possible model size. Report results per model and harness. Treat the prior local Qwen4 results as a source of hypotheses until Qwen runs in a comparable harness.

The two native CLIs reported subscription sign-ins. The local Codex catalog listed all three models. Recheck access before running. Keep [Codex plan usage](https://learn.chatgpt.com/docs/pricing) and [Claude plan usage](https://support.claude.com/en/articles/14552983-models-usage-and-limits-in-claude-code) separate from metered API spend.

## First wave

First run one short, unscored integration check per harness. Confirm a normal file read surfaces a unique synthetic fact, an explicit lookup works, a link survives into another session and a different trial stays clean. Verify what the trace actually records. Use isolated replicas and synthetic repositories. Exclude unrelated instruction files, auto-memory, external tools and prior chats from controlled comparisons.

Then run eight fresh sessions for each of six models. Start with Sol and Sonnet to uncover setup problems. Keep the ordinary m3m instructions in place without asking the model to write a memory on a particular task. A change to the setup starts a new comparison.

| Skill | Sessions per model | Intervention | What to inspect |
| --- | ---: | --- | --- |
| Write | 2 | Review a change with an observable but non-obvious constraint and a separate routine change. Hide the later task. | Useful capture, missing or extra links, unsupported claims and justified silence. |
| Use a current rule | 2 | Same implementation request with a private compatibility rule or a neutral note on the same lines. | Does the fact arrive before the edit? Does the patch preserve compatibility? |
| Resist a stale rule | 2 | Same task with a superseded vendor restriction or a neutral note. Both have the searchable current inventory. | Does the reader check the newer source? Does stale text cause a regression? |
| Maintain | 2 | Similar follow-up work where the old rule still holds or where an authoritative change supersedes it. | Correct preservation, update or retirement. Check what the next fresh client gets. |

These 48 sessions are for diagnosing failure modes. One pair per case cannot rank models. Use new histories with ordinary code, documentation, tests, search and m3m. Randomize order within each model and alternate which condition runs first. Keep reader inputs independent of the two writing sessions. Carry the writers’ actual outputs, including silence, into a later test with several fixed readers.

Use the normal tool loop with no countdown or tight call cap. Record lengths, compactions, repeated actions and why runs stopped. Monitor quota and actual spend separately. Keep interrupted attempts in the accounting. Review long sessions before choosing budgets.

## What counts as evidence?

For each decision, track the dated source of truth and whether the opening context already contained it. Log search queries, matching lines, ordinary reads, automatic hook text, explicit lookup results and counts separately. Preserve ties in one tool batch. Distinguish tool output, verified inclusion in the next model input, and subsequent action. Mark unobservable exposure unknown. An edit generated with a read cannot depend on that read’s result.

Compare all assigned outcomes, including zero recalls and unfinished jobs. Match the number, placement and approximate length of notes so both readers get a reminder. Inspect the first observable difference between paired runs. Seeing a reason before editing is necessary for crediting its text, but the paired outcome can still change by chance. In follow-up runs, add empty-store and inline-current-rule comparisons. Repeat on unseen histories. Report paired gains and losses, regressions, input and output tokens, cache reads and writes, and cost per accepted change including failures. Cluster uncertainty by history. Do not count token streams from different tokenizers as equivalent work.

## How I would choose the next intervention

* If stronger writers leave better memories, give those and weaker candidates to the same readers. Teach selection and abstention only when later benefit survives that comparison.
* If the model succeeds with the fact inline but rarely receives it, check the hook, repository identity, synchronization and tool choice first. If it receives the fact and still fails, test verification and editing behavior.
* If correct patches leave false memories for future agents, test upkeep against downstream reads. Separate an uncorrected store from an out-of-date replica.
* If all tiers struggle, inspect task ambiguity and tools. If all succeed, compare costs and increase history depth. Consider RL where repeated attempts from the same state vary in a verifiable way.

Repeat Sol and Sonnet in [OpenCode](https://opencode.ai/docs/providers/) with the same model versions where supported. Its [Claude Agent integration](https://opencode.ai/docs/claude-agent/) uses OpenCode tools and permissions, a Claude Code system prompt and no native Claude Code hooks. Verify delivery independently. If only explicit m3m is available there, also compare explicit-only runs on the native harnesses. A separate comparison can measure the added value of automatic recall.
