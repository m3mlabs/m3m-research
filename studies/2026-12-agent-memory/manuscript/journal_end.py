"""Opening claims and closing interpretation of the short article."""


def abstract(a):
    a.head("Abstract", 2)
    a.p(
        "When does a coding agent benefit from a decision saved by an earlier worker? We varied "
        "what remained searchable and what the worker handed on. We split 192 generated customer "
        "histories evenly between Astra in Codex and Opus in Claude Code. All 128 jobs with "
        "complete archives passed both with and without linked records. When two approvals "
        "expired, current records raised completion from 0 to 55 of 64. In a subset of 32, "
        "repository tests would have accepted five incorrect releases without the records and 29 with "
        "obsolete ones. In a separate comparison, Opus solved all 64 with maintained code "
        "comments and 48 with the same words in linked records."
    )
    a.p(
        "Can the agents produce that benefit themselves? When only the store crossed "
        "branches, new Opus sessions completed zero of 64 releases after routine work and 48 "
        "when the earlier worker was asked to hand off decisions through m3m. Both versions "
        "passed every immediate task. The handoff increased combined weighted token use by 65%. "
        "In a separate comparison, writers could choose how to hand off the work. Both readers "
        "could search any files they left. Also copying the same writer’s store raised passes "
        "from 49 to 59 of 64. All ten gains occurred where the writer left no handoff file. "
        "The interval for this gain included zero in a joint check across 40 comparisons."
    )
    a.p(
        "In public Python projects, Opus passed 49 of 59 repairs with links to earlier "
        "changes and 48 without. With edit locations supplied, a summary of an earlier "
        "commit gained seven repairs and lost seven across 167 jobs. On 114 of those jobs, "
        "adding the current discussion or a summary of it raised passes from 75 to 85. "
        "In full checkouts with no prompt about the discussion file, a linked summary "
        "moved passes from 84 to 86 without the file and 91 to 90 with it. "
        "In a separate replay, Opus filed 700 notes at integration. Querying locations "
        "found from the issue returned a supported statement of an earlier rule to keep "
        "on 26 of 952 later jobs. "
        "Preserving an otherwise inaccessible decision can change a later implementation. "
        "The benefit of a separate store depends on what survives through other channels."
    )


def interpretation(a):
    a.head("Discussion")
    a.p(
        "The best evidence for preservation comes from the jobs where we can prove what is "
        "missing. The identical visible histories permit incompatible correct programs. More "
        "search inside those histories cannot settle the choice. This result tells us what "
        "a retained decision can buy when an owner is unavailable. An organization still "
        "needs to know how often that situation arises and whether it may retain the decision."
    )
    a.p(
        "The case for a particular storage system is narrower. The clearest incremental gain "
        "came when one route crossed a branch boundary and an alternative was absent. Every "
        "writer could use m3m. These comparisons cannot tell us how often a writer without "
        "access to the tool would have left a file. A simple join recovered the "
        "approvals while the archive remained available. A well-placed comment worked after "
        "expiry. In public code a team could often link a decision to a test it already "
        "maintains. A fair competitor to a curated memory system can use the same curation "
        "to limit a search through Git. These alternatives also require someone to identify "
        "the decision, put it in the right place and keep it there."
    )
    a.p(
        "Filing rates alone would suggest focusing on the reluctant writer. Our more "
        "prolific writer gives a different reason to intervene. Many statements were "
        "accurate, yet few reached the search that a new assignment prompted. Some of "
        "those that did were warnings about a broken link. Suppressing every warning "
        "would remove these leads. Treating every warning as current advice would risk "
        "repeating an earlier error. A reader needs a way to check the underlying decision."
    )
    a.head("Which conclusions survive a wider uncertainty check?", 2)
    a.p(
        "We divided a 5% error budget among the 40 comparisons in our index. For rule "
        "accuracy, the resulting interval with the archive intact was −7.1 to +7.1 points. "
        "For the two expired rules it was +57.0 to +97.8. Assigning a handoff and naming "
        "m3m still improved releases when only the store crossed branches (+45.7 to +92.6). "
        "So did placing the correct words in maintained comments instead of linking them "
        "(+3.0 to +50.5). When writers could leave files, the extra gain from also copying "
        "the store was less certain (−3.6 to +39.4)."
    )
    a.p(
        "The effects for public repairs leave room for smaller gains. With 167 localized "
        "repairs the Opus interval for adding an earlier summary was −11.0 to +11.0 points "
        "under this check. With full checkouts on 59 jobs, the range for release pointers "
        "was −19.3 to +23.4. These intervals cannot settle a product decision that turns on "
        "a few points. A common error budget also cannot account for questions we chose "
        "after seeing earlier results."
    )
    a.head("What to collect in a team", 2)
    a.p(
        "Sample consecutive assignments, including work that produced no record and work "
        "that never merged. Ask the owner which prior decisions would change acceptance. "
        "Check which of those decisions a new worker could recover at the start, under the "
        "same permissions. Keep unknown cases separate. Then oversample jobs at risk of loss, "
        "retain their sampling probabilities and test the alternatives on isolated copies. "
        "Measure the number of interventions and the severity of accepted errors alongside "
        "test scores. A delay waiting for an answer and a wrong shipment call for different "
        "decisions even when neither job earns a pass."
    )
    a.p(
        "The size of the relevant effect matters. With independent pairs, ten percent "
        "disagreement and a two-point net gain, a two-sided exact paired test at five percent "
        "has about 25% power with 500 pairs and 93% with 3,000. Those are planning examples. "
        "Clustering by team and unequal sampling would change them. A simulation such as "
        "Eon’s Era could let us vary a negotiation, account renaming and revocation across "
        "multiple tools.",
        15,
        " We did not use Era. A simulation cannot measure how often a team loses a decision.",
    )
    a.head("How to test delayed credit", 2)
    a.p(
        "The intake tests tied on all 64 pairs. Breaking ties in favor of lower writer cost picked the losing history in all 48 cases with different release outcomes. Rewarding a change to the store favored the winner in 47 of those cases. But every worker asked to use m3m changed the store, including the 16 whose readers failed. This reward could recognize the instruction. It gave no guidance about which writes worked under that instruction."
    )
    a.p(
        "For training, sample several writers under identical instructions. Require a correct "
        "immediate patch. Give later workers the writer’s submitted store "
        "or the untouched one on the same new task. A writer earns credit for the difference "
        "in downstream success, with accepted errors tracked separately. Saving every reason "
        "or deleting every stale record can hurt that score. Test whether different actions "
        "on the same history produce repeatable differences before training a policy."
    )
    a.p(
        "A study of reinforcement learning across context resets showed that task reward "
        "can support persistent files within a long assignment.",
        14,
        " A stronger test here would let one policy write, revise and read across different "
        "assignments. Compare final reward alone with training those decisions separately at "
        "the same token budget. Hold out entire projects and change the reader at evaluation. "
        "We evaluated inference and fitted a simple ranker for attachment sites. We did not "
        "train a language model or estimate its potential gain from reinforcement learning.",
    )


def caveats(a):
    a.head("Limitations and disclosures")
    a.p(
        "The controlled contracts use random decisions, a reliable identity registry and "
        "deliberate expiry. The public sample favors merged, reproducible Python repairs. "
        "Earlier conversations outside the archive can be invisible. Some tasks may occur "
        "in model training data. We restricted project execution for public readers, and "
        "several experiments supplied the location to edit. Reusing a job across experiments "
        "does not increase the number of distinct assignments. Model comparisons can also "
        "change the client, instructions and tools."
    )
    a.p(
        "The m3m project requested this research to guide product development. An AI coding "
        "assistant designed and ran the experiments, assessed the qualitative evidence and "
        "drafted the paper. The same assessor revisited some judgments. Independent review "
        "and external replication are outstanding. We measured token use and test behavior. "
        "No organization deployed the interventions as part of this study."
    )
    a.p(
        "The technical report gives the chronology, uncertainty analyses and cases. The "
        "companion archive contains versioned protocols, derived records, analysis code, "
        "references and an offline verifier. It excludes credentials, raw client transcripts, "
        "model weights and the full external datasets."
    )
