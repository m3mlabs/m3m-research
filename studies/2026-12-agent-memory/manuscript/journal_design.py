"""Introduction and methods of the condensed, editable manuscript."""

SYM = "https://github.com/sympy/sympy/"


def introduction(a):
    a.head("A decision returns in another file")
    a.p(
        "In April 2023 a SymPy contributor argued for a convention. An actuator that pushes its endpoints apart should have a positive force. The same comment anticipated a difficulty for muscles, which pull inward.",
        (
            "SymPy, discussion of force direction, April 7, 2023, comment on issue 25035.",
            "discussion of force direction",
            SYM + "issues/25035#issuecomment-1500201808",
        ),
        " The convention entered the mechanics library later that month.",
        (
            "SymPy, “Refactored sign conventions of actuator and pathway classes in sympy.physics.mechanics,” pull request 25071, merged April 21, 2023.",
            "Refactored sign conventions of actuator and pathway classes in sympy.physics.mechanics",
            SYM + "pull/25071",
        ),
        " Four months and 160 first-parent changes later, a different module translated muscle tension into actuator force with a minus sign.",
        (
            "SymPy, “Implement start of musculotendon model in sympy.physics._biomechanics,” pull request 25567, merged August 22, 2023.",
            "Implement start of musculotendon model in sympy.physics._biomechanics",
            SYM + "pull/25567",
        ),
    )
    a.p(
        "We removed that sign on a copy of the accepted change. The forces reversed direction in a symbolic two-point example. All 307 executed tests in the four biomechanics test files still passed. We repeated the intervention on a December 2026 checkout and all 350 executed tests passed. Two executable examples added in October 2023 caught the error on their first revision and on the later checkout.",
        (
            "SymPy, documentation examples for the muscle force calculation, pull request 25744, October 11, 2023.",
            "documentation examples",
            SYM + "pull/25744",
        ),
        " We ran each comparison twice. The original sign was correct throughout.",
    )
    a.p(
        "The rule was already in the parent library. A careful reader could find it. The empirical question is whether another way to reach that information would change an agent’s decision, and whether a past worker could have anticipated that need. A different question arises when the team has lost the original record. We separate those two cases."
    )
    a.head("Why the comparison needs search")
    a.p(
        "Ko, DeLine and Venolia observed 17 Microsoft developers. One recurring difficulty was deciding whether an unusual value reflected an intentional exception or an oversight. Developers searched version history, looked up bug reports and asked authors. Sometimes an author was unavailable or the relevant email had a limited audience.",
        38,
    )
    a.p(
        "Developers report that version control makes it comparatively easy to find who changed what and where. The dependencies or constraints that motivated a change can be harder to recover.",
        21,
        " Ten of 24 practitioners interviewed across 17 companies mentioned asking colleagues about implicit decisions. One described documenting service interfaces while leaving their design rationale unwritten.",
        30,
        " A study tracing 63 commits across five Java projects located reasons and alternatives in issue reports and pull requests as well as in the commits themselves.",
        24,
        " These observations motivate a search across sources. They cannot tell us how often a future assignment depends on an otherwise unavailable decision.",
    )
    a.p(
        "Sutton’s “bitter lesson” about general methods that scale with computation motivates a testable concern for memory systems.",
        1,
        " As search improves, a hand-maintained description may lose much of its advantage over the source. A stronger index could also make a useful record easier to find. We therefore keep ordinary search in the control condition and add a record to the same working environment.",
    )
    a.p(
        "Earlier work demonstrates how selection changes the question. SWE Context Bench reports benefits from relevant experience alongside costs from poorly selected examples.",
        7,
        " MemDev-Bench supplies 4,869 earlier tasks for 555 targets and identifies both localization gains and mistakes from reapplying past experience.",
        8,
        " VibeMemBench selects 111 targets using evidence of a benefit under direct delivery. Eleven of twelve solver and memory-system combinations failed to beat the matched baseline when the systems had to build and retrieve the records themselves.",
        9,
    )
    a.p(
        "MemoryArena tests whether agents can act on what they learned in another session.",
        39,
        " DejaVuBench reports substantial variation across repeated streams as agents retain different lessons.",
        40,
        " Zhou and colleagues postpone the choice of what to summarize until the next task is known.",
        41,
        " We examine the same timing choice in code review, where a search can retrieve the original patch and a later reviewer must decide what to inspect first.",
    )
    a.p(
        "In the second DreamBench-SWE study, later tasks required evidence from earlier sessions. Keeping the original events raised the pass count from 21 to 82 of 180. Combining structured records with original evidence yielded 83 passes. The study established a benefit from preservation while leaving the relative merits of the memory systems open.",
        31,
    )
    a.p(
        "Li and colleagues ask who supplied the next starting state and which earlier requirements the evaluator still enforces.",
        35,
        " ChainSWE follows 304 issues across 54 Python projects, so a previous fix can affect the next one.",
        36,
        " We hold the later implementation baseline fixed to isolate what one worker communicates to another. We separately check how previously accepted behavior fares under further changes.",
    )
    a.p(
        "We ask how the survival of the source changes the value of a correct handoff. We vary whether an earlier rule is still current and what a later worker inherits. The primary outcome concerns the submitted program. Following the evidence available before the first edit helps explain why an implementation might change."
    )


def design(a):
    a.head("Study design")
    a.p(
        "We used two complementary populations. Matched histories let us hold a working environment fixed while changing its memory. Public histories supplied real tasks, pre-existing tests and constraints on what an engineer could have known at the time. We enrolled the main comparisons independently of the outcomes and recorded the plans in a private versioned repository. Follow-ups chosen after examining earlier results are identified separately. No study was registered externally."
    )
    matched(a)
    writer_design(a)
    public_design(a)


def matched(a):
    a.head("Matched releases", 2)
    a.p(
        "We drew 192 histories in eight families of Python integrations. Each history has a Git repository, an archive of 1,949 or 1,953 dated documents for 31 accounts, and a local m3m store. The task is to implement six customer-specific conversions for a December release. Each has two plausible policies. We draw the latest choice at random. One of two choices under each of three filing identities has changed since July."
    )
    a.p(
        "For example, Granite’s parcel export must encode two cartons shipped by air. The latest rules give 24 units and lane X. In July the same input would have yielded 12 units and AV. One rule is filed under a service agreement and the other under a former onboarding desk. A registry maps both to the trading name. The request supplies the top three matches from BM25 search over the three recent months. Readers can inspect any other available record."
    )
    a.p(
        "We used fresh sessions in Codex with Astra and Claude Code with Opus at medium effort. Each client handled one job per family in each of twelve blocks. We varied condition order within jobs and held the client, prompt, checkout and archive fixed. The agents could search files and history, read, edit, run checks and call m3m. The clients determined the sequence of actions. No countdown or reward for tool use appeared in the assignment."
    )
    a.p(
        "The m3m tool links an explanation to selected content. A search or read can return the explanation automatically. A worker can also ask for records explicitly, or modify them. All copies shared the product instructions and four background records. In one copy we supplied six current explanations, each tied to a line in the field mapping, with a date, approval identifier and rule. The archive copy lacked these six explanations. A third copy in 96 histories retained the six July explanations unchanged."
    )
    a.p(
        "All approvals remained searchable in 128 histories. In 64 histories, both versions of the two service-agreement approvals expired. The fixtures permit the retention of approved summaries. For each expiry history we enumerated all four combinations of the missing decisions. The repository, background records, search results and entire visible archive were identical across the four versions. A fixed implementation without access to the decisions can get both right in at most one of the four equally weighted possibilities. We compare against actual observed controls throughout."
    )
    a.p(
        "The full archives contained a median of 186,104 Qwen4 tokens. Joining the three identities and selecting the latest approval for each field reduced this to 479. The six explanations took 358. Either set would fit on a page. On 64 full archives we supplied the query results automatically. On 64 expiry histories we put the same explanations in comments on the corresponding lines, including July versions in Git and October revisions. Each comparison used fresh Opus workers and a new copy with the corresponding m3m records."
    )


def writer_design(a):
    a.head("What an earlier worker leaves behind", 2)
    a.p(
        "In the same 64 expiry histories we assigned fresh Opus sessions a separate intake validator before expiry. They received the six October approvals alongside ordinary release details. Building the validator requires knowledge of input types, while the later exporter needs the actual conversion rules. A worker saw either the background store alone or the six additional July records. The assignment never mentioned the subsequent task or requested a memory operation. The product instructions encouraged recording reasons future workers might miss."
    )
    a.p(
        "A fresh reader inherited either the resulting store or a copy taken just before the work. The writer’s code and conversation remained on a different workstream. Where we verified unchanged state, the two reader distributions coincide. We counted a zero difference for that history without sampling a reader. This estimates the effect of the information transmitted through the store. It leaves absolute success unobserved for those identical copies."
    )
    a.p(
        "After observing the routine writers, we added a test of responsibility. We split the 64 histories evenly between initially absent records and July records. Each job went to three new Opus workers. One received the routine assignment. A second also had responsibility for handing off decisions at risk of loss or contradiction. The third had the same extra responsibility and an instruction to use m3m. We specified both this comparison and its downstream test before collecting these sessions."
    )
    a.p(
        "We asked two questions. First, what fraction of target rules could we recover by an explicit lookup on the schema or exporter? Each rule had to stand alone without an active contradiction. The targets were the two expiring approvals for capture and the three changed approvals for upkeep. Second, did any of this help an actual worker? We restored the exact stores from routine and named-tool sessions for two fresh Opus readers, including identical stores. The endpoint was a correct December release. That comparison combines the assignment of responsibility with the instruction to use m3m."
    )


def public_design(a):
    a.head("Real issues and repairs", 2)
    sample(a)
    details(a)


def sample(a):
    a.p(
        "We used historical tasks from SWE-bench,",
        4,
        " SWE-rebench",
        5,
        " and its second release.",
        6,
        " We matched issue bodies to dated public records, excluded versions edited too late and checked commit ancestry before the pull request opened. Of 2,902 initial changes, 1,123 had an apparent timing conflict. Moving the checkout back along the first parent preserved the affected files in 389 cases. Excluding the remaining 734 left 2,168 assignments in 72 projects.",
    )
    a.p(
        "The subsets serve different purposes. A screening queue of 1,000 yielded 952 tasks suitable for a relevance audit. We inspected all 27 with cross-file leads and a sample of 100 others. Separately, checkout and test screening reached 412 Python jobs. In 167 across eight projects, the required failures and regressions reproduced twice. SymPy accounts for 77. A subset of 59 also belongs to the original queue. None of the 27 cross-file leads reached this subset."
    )


def details(a):
    a.p(
        "We also replayed the 952 assignments in time order within each project. A proposed link at integration could reappear when a later job opened the code. Using the eventual edits to choose 1,419 short reads gave this route a favorable test. One assessor rated all 1,924 earlier and later pairs identified by the reads, explicit lookups or a file index. We kept each first assessment. The assessor could see historical solutions, so these are retrospective judgments. A separate Qwen4 writer saw only material available at the earlier integration."
    )
    a.p(
        "For those 59 jobs, Opus edited files with access to the issue, its dated comments, normal file search, read-only Git and m3m queries. One store held a pointer to the intent and regression test for each earlier eligible release in the portfolio. We linked up to eight production hunks per release. The comparison store was empty. Project execution was disabled in the authenticated client. We ran the tests separately."
    )
    a.p(
        "For the larger panel of 167, we delivered the issue, up to two earlier search excerpts and numbered code windows around the old side of the historical edit. This gives all readers privileged localization. The windows can express the accepted Python patch in 152 cases. We kept all 167. We compared this base with adding either a short earlier commit excerpt chosen by weighted first-parent line attribution or a Qwen4 handoff from that same excerpt. Both additions were capped at 460 tokens. No author saw the later request."
    )
    a.p(
        "We sampled two paired reader seeds with a local four-bit Qwen4-35B-A3B checkpoint on a 48 GB M5 Pro Mac.",
        (
            "MLX Community, “Qwen4-35B-A3B-4bit,” pinned checkpoint 8f55c0174e, retrieved December 2026.",
            "Qwen4-35B-A3B-4bit",
            "https://huggingface.co/mlx-community/Qwen4-35B-A3B-4bit/tree/8f55c0174eea7d6ee46ccaefdc1b59b219800209",
        ),
        " Eleven of the first twelve reader calls exhausted their allowance of 2,560 generated tokens. We kept the original experiment and added separate one-draw checks using direct generation with 1,536 tokens and a text-only Opus reader.",
    )
    a.p(
        "Two categories of earlier notes produced strikingly different outcomes with Opus. We selected both categories after seeing the results. We compared each note to the base in three more rounds on the same 107 jobs. The estimate uses only new calls. It measures how well the difference recurs on the same work. It cannot establish the effect of rewriting a note."
    )
    a.head("Two ways to hand off the current issue", 2)
    a.p(
        "For the 114 jobs with dated comments before the pull request opened, a separate Opus worker wrote a handoff or abstained. In the first comparison we gave a fresh Opus reader the localized packet alone, with the discussion or with the handoff. We then asked whether the effect would survive when a worker could find the discussion anyway."
    )
    a.p(
        "Every Claude Code worker in the follow-up knew where to find both files in a full checkout. The earlier discussions in the searchable archive had a median of 1.35 million tokens, falling to 57,694 outside SymPy. The current thread had a median of 454. We compared ordinary search with two additions, a handoff linked by m3m to the issue URL or the discussion appended to the request. A worker could still open the separate file. For five abstentions the handoff condition reused the control response in each study. Neither comparison tests transfer to another issue. The operator chose the attachment point."
    )
    a.p(
        "To trace a decision, we selected 24 proposals for which a historical test distinguished two actions. We wrote small programs checking each choice and ran them twice on the opening checkout and on the historical solution before seeing the localized grades. In the full checkout we distinguished the evidence available in principle, the evidence actually returned before editing, the behavior of the code and the verdict on the entire repair. Only assignment to the alternative policies was experimental. Choosing to read a source could reflect prior uncertainty."
    )
    a.head("Outcomes and inference", 2)
    a.p(
        "For the integrations we scored each field across eight unseen inputs and required the exact type and value on every input. Whole-job success also requires the exact output keys and preservation of the input. Separate checks use 64 more inputs. We kept nonanswers in the denominator, coding requests for clarification separately. A successful public repair must turn every designated failure into a pass, preserve the designated passing tests and leave the tested files green."
    )
    a.p(
        "The unit of inference is the job. We averaged seed differences within a job, then took the paired mean across jobs. We use paired t intervals and exact sign randomization checks. If every difference is identical, a binomial bound on the unseen probability of a different result replaces a zero-width interval. For the repeat we use a Welch interval on the difference of two group means. We checked sensitivity to removing each domain or project and to weighting each project equally."
    )
    a.p(
        "We divided a two-sided 5% error budget among the three main integration tests, giving 98.33% intervals. At assumed paired standard deviations of 30, 45 and 40 percentage points, power was 91%, 86% and 89% for changes of 10, 20 and 15 points. We treated ten points as a material difference for the complete archive and the searchable issue studies."
    )
    a.p(
        "Each two-test family has a separate 5% budget, giving 97.5% intervals for routine transfer, writer instructions and the two handoff contrasts in each localized experiment. Standalone tests use 95% intervals unless specified. We also computed conservative simultaneous bounds across 21 comparisons and later expanded the calculation to 40. All estimates depend on the sampled tasks and model versions. Closely related assignments may move together."
    )
