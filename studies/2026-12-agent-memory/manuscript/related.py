"""Literature and bibliographic links in the research edition."""

from .layout import MONO, TEAL, TW, L, link

REFERENCES = [
    (
        "R. Sutton",
        "2019",
        "The Bitter Lesson",
        "https://www.cs.utexas.edu/~eunsol/courses/data/bitter_lesson.pdf",
    ),
    (
        "D. Wu et al.",
        "2024",
        "LongMemEval: Benchmarking Chat Assistants on Long-Term Interactive Memory",
        "2410.10813",
    ),
    (
        "D. Deshpande et al.",
        "2025",
        "MEMTRACK: Evaluating Long-Term Memory and State Tracking in Multi-Platform Dynamic Agent Environments",
        "2510.01353",
    ),
    (
        "C. E. Jimenez et al.",
        "2023",
        "SWE-bench: Can Language Models Resolve Real-World GitHub Issues?",
        "2310.06770",
    ),
    (
        "I. Badertdinov et al.",
        "2025",
        "SWE-rebench: An Automated Pipeline for Task Collection and Decontaminated Evaluation of Software Engineering Agents",
        "2505.20411",
    ),
    (
        "I. Badertdinov et al.",
        "2026",
        "SWE-rebench V2: Language-Agnostic SWE Task Collection at Scale",
        "2602.23866",
    ),
    (
        "J. Zhu et al.",
        "2026",
        "SWE Context Bench: A Benchmark for Context Learning in Coding",
        "2602.08316",
    ),
    (
        "G. Chen et al.",
        "2026",
        "MemDev-Bench: Does Memory Help Code Agents? Benchmarking Memory Systems over Real Repository Histories",
        "2610.27524",
    ),
    (
        "L. Fan et al.",
        "2026",
        "VibeMemBench: Evaluating Memory Systems for Coding Agents on Real Repository Coding Tasks",
        "2609.23570",
    ),
    (
        "X. L. Chen et al.",
        "2026",
        "REM: What to Store, When to Recall, What to Forget in Experience Memory for Coding Agents",
        "2610.27377",
    ),
    (
        "H. Xu et al.",
        "2026",
        "MemTrace: State-Consistent Memory for Long-Horizon Coding Agents",
        "2610.04838",
    ),
    (
        "T. Gloaguen et al.",
        "2026",
        "Evaluating AGENTS.md: Are Repository-Level Context Files Helpful for Coding Agents?",
        "2602.11988",
    ),
    (
        "Z. Yang et al.",
        "2026",
        "Context Has a Price: Adding and Removing Context for LLM Coding Agents under Prefix Caching",
        "2611.22238",
    ),
    (
        "L. Luo et al.",
        "2026",
        "Coding Agent Memory Post-training: Unlocking the Memory Potential of Pre-trained File Operations for Long-Horizon Tasks via Reinforcement Learning",
        "2609.34422",
    ),
    (
        "D. Porat",
        "2026",
        "Introducing the New Era: Living Enterprise Simulations for AI Agents",
        "https://www.eon.io/blog/introducing-the-new-era-living-enterprise-simulations-for-ai-agents",
    ),
    (
        "T. Mehtiyev et al.",
        "2026",
        "When Instruction Files Go Stale: Documentation Debt and Hidden Cost in Coding Agents",
        "2611.09802",
    ),
    (
        "Z. Ling et al.",
        "2026",
        "Coding Agents (Don't) Adhere to Process Requirements",
        "2612.12229",
    ),
    (
        "Y. Sehgal et al.",
        "2026",
        "Stratum: Repository Memory for Coding Agents Beyond the Context Window",
        "2610.36153",
    ),
    (
        "I. Waudby-Smith and A. Ramdas",
        "2020",
        "Estimating means of bounded random variables by betting",
        "2010.09686",
    ),
    (
        "T. D. LaToza, G. Venolia and R. DeLine",
        "2006",
        "Maintaining Mental Models: A Study of Developer Work Habits",
        "https://doi.org/10.1145/1134285.1134355",
    ),
    (
        "K. Al Safwan, M. Elarnaoty and F. Servant",
        "2022",
        "Developers’ Need for the Rationale of Code Commits: An In-breadth and In-depth Study",
        "https://doi.org/10.1016/j.jss.2022.111320",
    ),
    (
        "R. Alkadhi et al.",
        "2018",
        "How Do Developers Discuss Rationale?",
        "https://doi.org/10.1109/SANER.2018.8330223",
    ),
    (
        "M. El Mezouar et al.",
        "2022",
        "Exploring the Use of Chatrooms by Developers: An Empirical Study on Slack and Gitter",
        "https://doi.org/10.1109/TSE.2021.3109617",
    ),
    (
        "M. Sun et al.",
        "2026",
        "Recovering Fine-Grained Code Change Rationale from Multiple Software Artifacts",
        "2604.10345",
    ),
    (
        "N. Rao et al.",
        "2022",
        "Comments on Comments: Where Code Review and Documentation Meet",
        "2204.00107",
    ),
    (
        "I. Stetsenko",
        "2026",
        "Lore: Repurposing Git Commit Messages as a Structured Knowledge Protocol for AI Coding Agents",
        "2603.15566",
    ),
    (
        "R. C. Malo and T. Qiu",
        "2026",
        "PROJECTMEM: A Local-First, Event-Sourced Memory and Judgment Layer for AI Coding Agents",
        "2606.12329",
    ),
    (
        "W. Chu",
        "2026",
        "When Evidence Changes: Evaluating Memory Repair and Re-reading in Language-Model Agents",
        "2610.03902",
    ),
    (
        "M. Li et al.",
        "2026",
        "Learning to Commit: Generating Organic Pull Requests via Online Repository Memory",
        "2603.26664",
    ),
    (
        "A. Kleebaum et al.",
        "2019",
        "How do Practitioners Manage Decision Knowledge during Continuous Software Engineering?",
        "https://ksiresearch.org/seke/seke19paper/seke19paper_206.pdf#page=4",
    ),
    (
        "S. Singh",
        "2026",
        "DreamBench-SWE: A Multi-Session Memory-Hygiene Benchmark for Software Agents",
        "2608.20664",
    ),
    (
        "X. Zheng et al.",
        "2026",
        "History-Aware and Scope-Constrained Skill Evolution for Coding Agents",
        "2612.28888",
    ),
    (
        "Y. Wu et al.",
        "2026",
        "SWE-Together: Evaluating Coding Agents in Interactive User Sessions",
        "2606.29957",
    ),
    (
        "J. Yan et al.",
        "2026",
        "HiMPO: Hindsight-Informed Memory Policy Optimization for Less-Entangled Credit in Long-Horizon Agents",
        "2606.16285",
    ),
    (
        "Y. Li et al.",
        "2026",
        "From Tasks to Projects: Long-Horizon Software Engineering Agents",
        "2612.21569",
    ),
    (
        "Q. Jin et al.",
        "2026",
        "ChainSWE: Benchmarking Coding Agents on Multi-Bug Software Maintenance",
        "2607.02606",
    ),
    (
        "A. Gretton et al.",
        "2012",
        "A Kernel Two-Sample Test",
        "https://www.jmlr.org/papers/v13/gretton12a.html",
    ),
    (
        "A. J. Ko, R. DeLine and G. Venolia",
        "2007",
        "Information Needs in Collocated Software Development Teams",
        "https://doi.org/10.1109/ICSE.2007.45",
    ),
    (
        "Z. He et al.",
        "2026",
        "Benchmarking Agent Memory in Interdependent Multi-Session Agentic Tasks",
        "https://proceedings.mlr.press/v306/he26am.html",
    ),
    (
        "D. Fan et al.",
        "2026",
        "DejaVuBench: Do Agents Learn from Experience over Ultra-Long Horizons?",
        "2612.10884",
    ),
    (
        "Y. Zhou et al.",
        "2026",
        "Just-in-Time Memory: Learning to Curate Task-Adaptive Memory for LLM Agents",
        "2609.27334",
    ),
    (
        "T. Zimmermann et al.",
        "2005",
        "Mining Version Histories to Guide Software Changes",
        "https://doi.org/10.1109/TSE.2005.72",
    ),
]

VENUES = {
    1: "Essay",
    15: "Eon, updated 17 December",
    20: "ICSE, 492-501, table 2",
    21: "Journal of Systems and Software 189, 111320, fig. 5",
    22: "SANER, 357-369",
    23: "IEEE Transactions on Software Engineering 48(10), 3988-4001",
    30: "SEKE, sections III.B and III.C",
    37: "Journal of Machine Learning Research 13, 723-773, eq. 4",
    38: "ICSE, 344-353, section 5.6",
    39: "ICML, PMLR 306, 41975–42005",
    42: "IEEE Transactions on Software Engineering 31(6), 429–445",
}


def entries(b, indices):
    for i in indices:
        author, year, title, source = REFERENCES[i - 1]
        direct = source.startswith("https://")
        address = source if direct else "https://arxiv.org/abs/" + source
        venue = VENUES[i] if direct else f"arXiv {source}"
        b.anchor("ref" + str(i))
        b.text(L, b.y + 10.6, f"{i:02}", MONO, 10.6, TEAL)
        b.para(
            f"<b>{author}</b> ({year}). {link(address, title)}. {venue}.",
            x=L + 25,
            w=TW - 25,
            size=10.6,
            leading=13.3,
            gap=2.9,
        )


def bibliography(b):
    b.page("references", "Sources   /   1 of 2", "References")
    b.note(
        "Titles open the cited records. Years refer to the publication, source announcement or first preprint. We use the authors' reported findings to motivate comparisons. We do not combine their estimates with ours."
    )
    b.space(1)
    entries(b, range(1, 22))


def bibliography_end(b):
    b.page("more-sources", "Sources   /   2 of 2", "References continued")
    entries(b, range(22, len(REFERENCES) + 1))
    b.space(4)
    b.rule()
    b.note(
        "Repository examples link directly to dated issues or changes in the text. Dataset revisions, hashes, individual assignment URLs and evidence decisions are part of the accompanying research archive."
    )


def precedents(b):
    b.page("precedents", "Research context", "What would an ordinary log buy?")
    b.lead(
        "A comparison against a worker who cannot recover a missing fact tests preservation. A team that keeps its original conversations has a stronger alternative. It can search for the fact, open its source or ask a colleague."
    )
    b.head("Keeping the original event")
    b.para(
        "DreamBench-SWE [31] sets up later engineering tasks that require evidence from earlier sessions. One example has a private export marker that the later worker cannot recover from the checkout. Singh’s second study reported the following results on executable checks."
    )
    b.grid(
        ["What carried across sessions", "Passed", "Rate"],
        [
            ["No external memory", "21 / 180", "11.7%"],
            ["Verbatim event memory", "82 / 180", "45.6%"],
            ["Typed records with original events", "83 / 180", "46.1%"],
            ["One hosted Mem0 configuration", "97 / 180", "53.9%"],
        ],
        [304, 94, 84],
        dy=21,
    )
    b.caption(
        "External evidence.",
        "DreamBench-SWE v2.1, abstract [31]. The comparisons with no external memory survived adjustment. The study could not establish a ranking of the three approaches that kept information. Two planned tests of mechanism were unavailable.",
    )
    b.para(
        "Our controlled release jobs always include an archive. In one group two approvals expire. In the native issue study, all readers can search the discussion. Some can also encounter a handoff, and others receive the discussion with the request. These comparisons separate preserving evidence from making it easier to find."
    )
    b.head("When the work changes")
    b.para(
        "EvoGraph [32] uses a history of skill changes and restricts their reuse and revision by repository. We focus on narrower obligations. A single customer, field or implementation choice may change while nearby decisions remain in force. We test for both obsolete advice and the loss of a correct replacement."
    )
    b.head("Who can close an information gap?")
    b.para(
        "SWE-Together [33] takes 109 tasks from recorded interactions and lets a simulated user intervene. Our release workers can ask about a genuine gap, but nobody replies. We report clarification requests separately from completed releases."
    )
    b.para(
        "HiMPO [34] gives a memory update credit for changing the likelihood of the target answer. We can instead compare which hidden behaviors a later program implements. The result still depends on the reader, which makes a single release a noisy measure of its writer."
    )


def developers(b):
    b.page("developers", "02   /   Research context", "Where engineers leave decisions")
    b.lead(
        "A repository can record every edit and still leave a reader asking why an alternative was rejected."
    )
    b.head("Recovering a reason")
    b.para(
        "A Microsoft survey drew 157 responses to 1,000 invitations [20]. Of those responding, 66% saw understanding the reasons behind code as a serious problem."
    )
    b.para(
        "Ko and colleagues observed 17 Microsoft developers [38]. To decide whether an unusual value was deliberate, engineers examined change history, searched bug reports and asked authors. In one case the author was unavailable. Some reasons stayed in private email."
    )
    b.para(
        "Developers found it easier to recover who changed what from version control than to recover the constraints behind a change [21]. In interviews with 24 practitioners at 17 companies, ten mentioned asking colleagues to recover implicit decisions [30]. One described documenting service interfaces while leaving the design rationale unwritten."
    )
    b.head("What might be missing from a checkout")
    b.para(
        "Alkadhi and colleagues [22] examined 7,500 IRC messages from three open-source projects. On average, a quarter contained some element of rationale. In a study of Slack and Gitter, developers sought timely answers from peers. The authors identified both history retention and better search as opportunities [23]. Those are separate interventions in our experiments."
    )
    b.para(
        "A study tracing 63 commits in five Java projects [24] found goals commonly visible in commit messages or pull requests. The underlying need and the alternatives appeared more often in issues and pull requests. A study of documentation in code review [25] also found reviewers proposing text to preserve a clarification for later readers."
    )
    b.head("Where a coding agent could keep it")
    b.para(
        "Lore [26] proposes writing structured decisions directly into Git commit messages. Projectmem [27] maintains a log of issues, attempts and decisions that can warn a worker before an edit. Learning to Commit [29] derives project conventions by comparing attempted historical repairs with accepted changes. The first two can preserve a specific exception. The third can learn a pattern that no individual author wrote down."
    )
    b.head("The denominator a team needs")
    b.para(
        "A thousand messages can repeat one rule. One sentence can govern a release. We count future assignments, tracing which rules reached the worker and which changed the tested result."
    )
    b.note(
        "The surveys and artifact studies address human work. They motivate the choice of channels. None supplies a prevalence estimate for our expiry condition or a conversion from message counts to agent performance."
    )


def prior_work(b):
    b.page("related", "Research context", "Why the comparison matters")
    b.lead(
        "Can better search over a growing record make deliberate memory unnecessary? We borrow Sutton's argument for scalable search and learning [1] as an analogy. Here, the question is whether a handoff adds value to the evidence a team already keeps."
    )
    b.head("What the benchmarks ask")
    b.para(
        "LongMemEval [2] tests recall and updates across conversations. MEMTRACK [3] follows changing workplace tools. MemoryArena [39] asks whether agents can use feedback on dependent tasks after a session ends. DejaVuBench [40] reports different outcomes across repeated streams as agents retain different lessons. We score the code produced after a handoff and repeat some tasks to see how much changes without new information."
    )
    b.para(
        "SWE-bench [4] and the two SWE-rebench releases [5] [6] make executable comparisons possible. We use historical tasks from these collections, reconstruct the evidence available at assignment, and test whether a past fix can still be detected in a later tree. Our scores refer to these reconstructions."
    )
    b.head("The choice of earlier work changes the question")
    b.para(
        "SWE Context Bench [7] finds benefits from relevant experience and costs from poor selection. MemDev-Bench [8] links 4,869 earlier tasks to 555 targets. Its authors report improved localization, failures from reapplying old solutions and process detail lost in compression. JitMem [41] delays summarizing experience until a new question arrives. We compare early and deferred summaries of the same changes."
    )
    b.para(
        "VibeMemBench [9] includes 111 targets selected because an earlier experience helped a reference solver. Four of five other solvers improved with direct delivery. In 11 of 12 system and solver combinations, constructing and retrieving memories failed to beat the baseline. Such selection is informative about transfer from a known opportunity. We also need to know how often an ordinary writing policy creates such an opportunity."
    )
    b.head("What we vary here")
    b.para(
        "REM [10] varies the organization and timing of experience reuse. MemTrace [11] checks whether earlier evidence still matches the current state. Our intervention varies which original records survive, which assertions are updated, and what a later worker inherits from a real earlier session. A paired design lets us ask which code decisions change even when overall task success stays fixed."
    )
    b.para(
        "Repository instructions can induce extra work [12]. Fewer retrieval actions need not imply lower cost under caching [13]. We keep tools and routine instructions available on both sides, measure tokens by cache class, and treat learning a policy from downstream reward [14] as a further experiment."
    )


def boundaries(b):
    b.page("boundary", "Research context", "Three ways a result can mislead")
    b.lead(
        "Finding the right file, following the right procedure and leaving a correct program are different outcomes. A change in any one of them can be invisible to a study that measures only the other two."
    )
    b.head("Correct work can hide a neglected correction")
    b.para(
        "Mehtiyev and colleagues [16] compared stale, repaired and removed instructions across 22 tasks. For one stale test command, Sonnet needed about two additional tool calls per run. In the other two settings the authors could not distinguish the cost. Agents often recovered from the immediate error. None updated the underlying instruction file."
    )
    b.para(
        "How severely can an obsolete instruction affect a reader? How much harm does an earlier engineer actually prevent? We vary the quality of inherited records in the first comparison. We preserve or bypass an earlier worker’s exact store changes in the second."
    )
    b.para(
        "Chu [28] studies the cost of repair in a different domain. Updating part of a record can beat rebuilding while still costing more than rereading a short source. Our cost analysis likewise treats recovery from the underlying archive as an alternative to maintaining a separate summary."
    )
    b.head("A process can happen without an instruction")
    b.para(
        "Ling and colleagues [17] examined 100 SWE-bench Pro tasks and four models. Even after removing particular requirements, the models still followed the corresponding procedure in roughly 28% to 42% of the evaluated instances. Observing that an agent found or followed a rule does not tell us that supplying the rule caused its behavior."
    )
    b.para(
        "An agent can infer the right conversion, encounter it through ordinary search or get the same explanation twice. We therefore retain assignments where a record never surfaced, where both copies found the evidence and where a correct choice came with no observable receipt. Conditioning the primary comparison on a successful lookup would discard part of the effect."
    )
    b.head("The right file can still lead to the wrong edit")
    b.para(
        "The Stratum study [18] reports that a fresh reader named the root-cause file in 21 of 24 trials with inherited experience and six of 24 with retrieval alone. The 24 trials covered eight bugs. That result concerns locating a problem. Our public repair tasks with supplied windows deliberately hold much of the localization work fixed."
    )
    b.para(
        "This can underestimate the value of an excellent pointer. It also makes the cost of a misleading instruction harder to dismiss. We separately measure which real code reads can return a record, and give file-editing agents a complete checkout on part of the panel."
    )
    b.note(
        "These comparisons come from research preprints. Their task counts, instruction formats, products and outcomes differ from one another and from ours."
    )
