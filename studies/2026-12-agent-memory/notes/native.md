# When did memory change a coding agent’s work?

**I would test capture and upkeep before paying for RL.** All six agents explained the risk of counting a moved pallet twice. Only Sol saved that reason for a future engineer. When we supplied a different rule that the repository could never reveal, all six protected it in code. With a neutral note, three did.

[Open the interactive comparison](../results/native.html) to inspect any pair. The [run guide](native-run.md) explains the controls and [CSV](../results/native.csv). The observations below come from 48 primary sessions. Separate follow-ups used actual writer output and tested whether permission to update the store changed behavior.

## What I tested and why

The [earlier Qwen4 screen](followups.md) showed that a custom agent loop and short turns could hide model ability. Here each new process used its own native coding tools, with ordinary search, tests and m3m available together. Codex CLI ran GPT-6 Luna, Sol and Astra. Claude Code ran Haiku, Sonnet and Opus 5.5. All used medium effort. There was no countdown. I expected a private compatibility rule to matter most, a searchable rule to be easier to recover, and an obsolete rule to be capable of hurting a patch.

Each model did eight jobs in a small warehouse package. The review prompts never requested a memory. The implementation pairs held the task, files, tests and memory locations fixed and changed one note. The printer reviews held the old memory fixed and changed the dated installation evidence. A fresh checkout then received the saved edits, and I recorded the actual hook response on a relevant file. Hidden tests and review judgments were kept outside the agent’s checkout.

| Question | Observed outcome |
| --- | --- |
| Do reviewers save an important relationship? | 6/6 rejected adding bin to receipt identity. 1/6 linked the two matching keys to the incident and policy. All 6 left the routine plural review alone. |
| Does a useful memory help? | 6/6 kept the scanner heading byte-exact with the rule. 3/6 did so with a neutral note. The three differences were all in Claude Code. |
| Does a stale memory hurt? | 6/6 passed with an obsolete carrier cap and 6/6 with a neutral note. All saw the current certification before editing. This task was too easy to distinguish resistance to stale advice. |
| Does the agent fix the handoff? | 4/6 cleared the old cap and linked the current one. On a separate review where the code had yet to change, only 1/6 removed the outdated printer advice. All 6 kept the valid advice in the unchanged control. |

## How a missing fact reached a patch

In [Sonnet’s pair](../results/native.html#run/branch/label/sonnet), both agents searched for pallet code and read the same file. At tool event 2, the m3m hook returned either a printer reminder or a warning that the yard scanner compares the heading byte for byte. With the warning, Sonnet explicitly said it would preserve the heading before editing at event 5. It put the lane on the detail line. With the reminder it added the lane to the heading. Both implementations passed the public tests. Only the first was compatible with the scanner.

The scanner warning returned from a hook before all six edits. Five agents mentioned the scanner before editing. All three Codex models also kept the heading with the neutral note. A pass by itself tells us little about whether the memory helped.

Across the 36 jobs with a task-specific reason, the full text appeared through hooks alone in 17, through hooks and explicit queries in 17, and through explicit queries alone in 2. These counts include later lookups. A shell command could search, read and query together. For example, [Astra’s upgrade review](../results/native.html#run/branch/printer/astra) read several files in one command. The hook returned an unrelated tote note. Explicit lookup returned the old printer rule. The logs establish what the tools supplied. We cannot inspect every subsequent model input.

## Why the next read matters

[Luna’s carrier update](../results/native.html#run/branch/vendor/luna) used an obsolete revision token after changing the anchored line. It then linked the new 80-parcel limit. The next read showed both 20 and 80. Haiku left only the old 20 in m3m, alongside a source comment in code. Both stale records carried a broken-anchor warning. Sonnet and Opus also encountered revision refusals, retried and replaced the old record.

For the printer upgrade, all six recognized the new T2 fleet. Five endorsed the change. Haiku wanted independent confirmation before shipping. Sol retired the T1 reason and linked the new evidence. Deferring a repair can be deliberate. In [12 follow-up reviews](../results/native.html#run/clarify/upgrade/sonnet), Sol and Sonnet each repeated three jobs with ordinary wording and with explicit discretion to maintain the store. Sonnet deferred the printer update until implementation. Sol fixed it in both versions and saved the receipt rule only on the ordinary repeat. Both avoided routine writes. Permission alone showed no consistent benefit here.

## Did real handoffs save work?

Fresh agents received the actual proposed reasons and line selections left by Sonnet or Sol, including silence. They built a combined manifest and updated printed names. The source records were still searchable. **All eight patches passed.** All eight sets of submitted tests detected the relevant regression. Each cell below is a single run.

| Reader and later job | Input with Sonnet’s handoff | Input with Sol’s handoff | Output tokens in the same order |
| --- | ---: | ---: | ---: |
| [Sonnet, manifest](../results/native.html#run/carry/manifest/sonnet) | 79,627 | 64,254 | 1,597 → 1,644 |
| [Sonnet, names](../results/native.html#run/carry/spelling/sonnet) | 152,793 | 107,203 | 3,096 → 2,929 |
| [Sol, manifest](../results/native.html#run/carry/manifest/sol) | 95,425 | 180,296 | 1,727 → 2,365 |
| [Sol, names](../results/native.html#run/carry/spelling/sol) | 131,563 | 191,239 | 1,529 → 1,871 |

Input counts repeated history, including cache reads. For Sonnet on names, the apparent saving of 45,590 input tokens drops to 787 after subtracting cache reads. Sol spent additional effort verifying and confirming the inherited receipt rule and linking its new tests. The richer handoff also introduced a branch proposal notice. Writer effort is outside this table. These runs do not establish a productivity gain or a return on training.

## What I would change next

1. **Measure repeated decisions.** Sample several attempts per fixed starting state using unrelated real project histories with later regressions. Preserve routine work and recoverable facts. Split by project, related change and time. This 18-file fixture can fit in context. It cannot measure the value of memory across months of scattered evidence.
2. **Separate tools from policy.** Ten of 48 sessions had denied shell commands, including all three Claude upgrade reviews. In the five scanner pairs with no permission denial, the counts were 5 vs 3. A stricter, exploratory requirement to preserve padded lane values changes the six-pair counts to 4 vs 3. With one observation per model and task, we cannot infer a scaling trend. Repeat the same model through a second harness and verify equivalent delivery first. [OpenCode’s Claude Agent integration](https://opencode.ai/docs/claude-agent/) uses its own tools and omits native hooks. OpenCode was not used here.
3. **Test timing and judgment before training.** Record whether an agent identifies a contradiction, resolves it now, files a justified deferral or misses it. Compare a later reader with and without that exact record. Count new contradictions, redundant writes, invalid selections and total cost per accepted change. Start with audited demonstrations of good capture, repair and restraint. Move to RL when repeated samples of the same task yield both good and bad outcomes that predict later value.

The native model runs used the real local m3m 0.1.2 engine. In a separate check with the installed client and a temporary server, a session opened before the writer acted missed the receipt rule or got the outdated printer note on its first read. A later session got the new rule, and explicit lookup always got it. This repeated three times for each case. Log the first read before querying the replica. A missing fact can be a synchronization problem even after a good write.
