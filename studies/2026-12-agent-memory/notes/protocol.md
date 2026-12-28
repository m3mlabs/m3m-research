# Does Qwen4 have room to improve at cross-session memory?

## Decision before the first model trial

This screen tests a frozen local Qwen4-35B-A3B in small Python maintenance tasks. It asks whether **the same assignment** sometimes succeeds and sometimes fails, whether the answer changes when earlier knowledge is present, and whether the writer spontaneously leaves that knowledge for a later engineer. We will make no inference about exposure to m3m during pretraining.

I expect the existing prompt to change the rate of writing more than it changes what can be achieved in cases with obvious in-code evidence. I expect the strongest benefit on deployment constraints absent from the later agent's files. An obsolete constraint might actively hurt. A perfect score can coexist with an expensive investigation.

Use eight fixed seeds per assignment and condition. Screen an assignment as mixed at 1–7 successes and describe it as a stronger candidate at 2–6. Report 0/8 and 8/8 as **observed** extremes. Neither proves saturation. For an independent binomial sample the two-sided exact 95% bound after 0/8 reaches 37%, and the lower bound after 8/8 is 63%. Show rates for each case, with paired changes. Do not treat repeated samples from one handoff as independent histories. No training, success-based filtering, or threshold adjustments on this screen.

## Cases and potential shortcuts

These are deliberately small synthetic diagnostics with review followed by implementation. One episode includes two reader futures. The design uses seven substantive writer prompts and one negative control. We show all cases, including easy and difficult ones.

| Family | Knowledge available to the first agent | What can go wrong later |
| --- | --- | --- |
| Hosted and onsite reminders | Two different private installation decisions | Identical later requests and files require incompatible behavior. A single blind edit cannot satisfy both. |
| Rate limit | Exact legacy message match in the initial conversation | A browser fix can break existing clients. A comment already suggests another path. |
| Settlement | Searchable incident and misleadingly similar reporting terminology | Partition by customer instead of the provider's posting account. |
| Organization visibility | Searchable partner decision across two modules | Change signup and miss the import fallback. |
| Legacy and upgraded receivers | Same original vendor limit, same reader task, different current records | Drop data by ignoring the restriction or retain a restriction after it expires. |
| Diagnostics | In-code comment and handbook | An extra check leaks into setup. This adapts the relationship in m3m issues 1028 and 1050. |
| Greeting | Self-evident local behavior | Add needless memory to a routine edit. |

The rate limit and reminder cases adapt ideas from an earlier internal issue. The code and records are new. The reminder pair is a constructed information test. It measures sensitivity to evidence and must stay separate from any estimate of typical engineering productivity. The greeting is a control. The upgraded export world reuses the legacy writer exactly. Every case is solvable with the given tool budget when the relevant facts are available.

## Conditions and handoff

Each fixed-patch reviewer has the ordinary search, read, public test and m3m command tools. It may record a mem. It sees neither the follow-up nor the scoring criteria. Run both with the shipped core reminder and with the same tools but no reminder. Only the standard reviewer's memory feeds the primary actual-memory readers. Reviewers cannot edit source or documents. This isolates a store handoff, and excludes other useful ways to preserve knowledge.

Rebuild a fresh repository, conversation, hook state and scratch store for every reader. Give all readers the same code, public checks, search, editing and m3m tools, and standard reminder. Shuffle the case and reader order inside each seed. The following four conditions identify different mechanisms.

1. **Empty.** No inherited mem. Agents may search and use m3m.
2. **Actual.** Restore exactly the prior reviewer's proposed reasons and resolved selections. Verify them before advancing time. When the reviewer wrote nothing, reuse the empty outcome.
3. **Reference.** Restore the hand-authored review-time claim through the same mechanism. Leave it proposed. An update to the inventory may subsequently break its anchor.
4. **Inline.** Place the relevant current evidence directly in the initial prompt, without an inherited mem. This is a diagnostic for following known information. It also changes timing and salience. For the upgraded receiver, it explicitly conveys the newer fact.

The greeting control has only empty and actual conditions. The identical no-memory reminder prompt is run once per seed and the resulting edit graded against both deployments. Count replayed artifacts once for physical resource use. No empty memory is silently replaced by a good one.

## Scoring and interpretation

- **Capture** measures accepted mems, links to a runtime file, and coverage of all reference files. File coverage is structural. We inspect reason text and stored spans separately. Many correct memories can differ from the reference. Capture conditional on an opportunity being visible is distinct from discovering the opportunity.
- **Delivery** requires the full reason to appear in a returned tool observation followed by another model invocation. Time ordering uses the next model turn. Multiple parallel calls are chosen together. A count alone does not establish that the agent saw the reason.
- **Behavior** uses output on hidden examples. Report both the requested behavior and the complete score including compatibility, safety constraints and untouched code. Record empty outputs, truncation, invalid tools and interpreter limitations. A saved correct patch can pass even if the response was cut short. Review failures before attributing them to the model.
- **Gain** compares helped and harmed pairs for the same reader seed and repository. A changed output in one pair is not proof of a reasoning process. Paired outcomes, exposure timing and follow-up evidence checks together support an interpretation.
- **Training signal** is the fraction of all size-four groups drawn from a case's eight binary outcomes that contain both wins and losses. Report it on fixed inputs separately from the joint writer and reader distribution. A mixed actual reader cell can come from different writer outputs. It does not establish variance under a single fixed state. If neither success nor failure varies in a group, a binary group-relative update has no ranking signal.
- **Cost** includes output tokens, total input tokens across turns, newly prefetched input, tools and elapsed time. A reused result counts economically in each applicable scenario. Reader costs alone do not estimate net savings. Keep writer, evaluation and future maintenance costs separate.

The priority for further work is cases where a reader can use correct evidence and the ordinary policy leaves correct outcomes unrealized. A sustained quality ceiling calls for measuring effort and moving to richer histories. A persistent floor even with current evidence calls for checking the task, model, budget and grader. If reminders suffice, test prompt transfer before training. Save a separate set of unseen histories for any claim about improvement.

## Run limits

Qwen4-35B-A3B, MLX four-bit conversion at 8f55c0174eea7d6ee46ccaefdc1b59b219800209. Start with low reasoning effort, temperature 1.0, top-p 0.95 and top-k 20. Cap context at 16,384 tokens, each generation at 1,400 and a session at 3,500 generated tokens. Allow nine tool calls on review, twelve on implementation. No agent receives network access, the host shell, the hidden grader, another conversation or a production store. Generated source is evaluated by a bounded pure-function interpreter. An ordinary read or edit produces a real m3m hook event. Literal search returns matching lines without an automatic hook. This is a custom local agent, with the same weights in both roles.

The study measures a narrow slice of work in small repositories. It cannot estimate how often these situations occur in production, how distributed teams operate over months, or what any fine-tune will save. The fixtures are too small to evaluate long-context scaling or a large store. The experiment is intended to decide where to invest in the next one.
