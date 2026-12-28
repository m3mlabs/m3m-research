"""Results shared with the long paper. Keep conclusions scoped to the specific study."""

from .figures import point


def cells(label, key, places=1):
    r = point(key)

    def pp(name):
        return f"{100 * r[name]:.{places}f}"

    return [label, r["n"], r["gained"], r["lost"], pp("mean"), pp("lower") + " to " + pp("upper")]


def core(a, heading="Results"):
    if heading:
        a.head(heading)
    a.head("When the archive sufficed", 2)
    a.p(
        "All 480 release sessions finished. On the 128 jobs with complete archives, both clients solved every job in both conditions. Only 216 of 768 approvals appeared in the initial search results. The workers recovered enough to implement all 552 other rules correctly. The interval excludes a ten-point average benefit on this distribution. It says little about harder searches."
    )
    a.grid(
        "Table 1. Change in the share of correct rules per job",
        ["Comparison", "Jobs", "Gains", "Losses", "Points", "98.33% interval"],
        [
            cells("Add to full archive", "A1"),
            cells("Add after expiry", "A2"),
            cells("Current vs. July", "B"),
        ],
        [2.18, 0.5, 0.61, 0.64, 0.65, 1.92],
        "The first two comparisons add six current handoffs and score either all six rules or just the two expired rules. The third refreshes six July handoffs and scores the three revised rules in both archive conditions. Gains and losses count jobs with higher or lower accuracy. Intervals are in percentage points.",
    )
    a.head("When the archive lost an approval", 2)
    a.p(
        "After expiry, no archive-only worker correctly implemented either lost rule. With the current handoff, 55 of 64 workers implemented both and finished the entire job. Astra solved 31 of 32 and Opus solved 24 of 32. The paired gain ranged from 83.9 to 89.3 points when we omitted each domain in turn. Testing each submission with 64 extra inputs changed none of the 2,880 rule scores."
    )
    a.p(
        "The four surviving rules also improved, from 40 to 248 correct out of 256. In 205 of those 208 gains we found the necessary approval in both sessions before the first export edit or the end of the session. Missing a single part of the specification often led the worker to withhold the whole export. Counting the four retained rules as additional information supplied by memory would overstate what the worker learned."
    )
    a.p(
        "Every archive-only worker facing an expired approval raised a concern. Forty-three explicitly asked for clarification. Nobody received a reply. If a free reply resolved every failed job with such a request in each condition, the gap in completion would fall to 25 points. With equally effective attention to every unresolved caveat it would vanish. The comparison measures autonomous completion in the absence of an owner."
    )
    a.head("How the decision reached the code", 2)
    a.p(
        "Astra’s third tool call on Granite read the field map and searched for the account. The m3m hook returned the multiplier of twelve. A later status check returned the same rule before the first attempted edit on call eleven. The resulting program multiplied by twelve. In the matched session with no preserved rule the worker asked for the missing approvals."
    )
    a.p(
        "Of the 64 jobs with current handoffs after expiry, 56 received both lost decisions in tool results before editing or stopping. In 43 the first return came automatically, in eight through an explicit request, and in five through both at the same step. All 55 successful jobs were among those 56. The 35 first returns that involved a search and an automatic delivery also read the linked file. One cannot tell which operation triggered a mixed call from the search event alone."
    )
    a.p(
        "These observations trace the opportunity to use a fact. Logged returns can be clipped. A worker who asks for the right evidence may also be better at the task. We attribute the paired result to the offer of the handoff, including the extra information it contains. Selecting workers who happened to receive it would change the question."
    )


def upkeep(a):
    a.head("What an old record can do", 2)
    a.p(
        "On 64 three-way comparisons with full archives every version passed, even with July records in the store. In the remaining 32 the archive had lost two approvals. Zero jobs passed with the archive alone, zero with the July records and 26 with October records. Twenty-seven workers given the July version implemented five correct rules and followed the superseded choice on the sixth."
    )
    a.p(
        "Consider the Venture tracking label. July specified an LP- prefix and a minimum of six digits. October required PK and at least eight digits. On input 42 the old implementation would produce LP-000042. The refreshed implementation would produce PK00000042. Both satisfy the original tests. Their difference matters to a customer relying on the October specification."
    )
    a.grid(
        "Table 2. What would have passed the original release tests?",
        ["What remained after expiry", "Correct", "Accepted error", "Stopped"],
        [
            ["Archive only", 0, 5, 27],
            ["Archive and July", 0, 29, 3],
            ["Archive and October", 26, 4, 2],
        ],
        [2.82, 1.09, 1.5, 1.09],
        "Exploratory replay on the same 32 jobs. A stop fails an original check. An accepted error passes both original checks and fails the hidden contract. We restored the original tests and ran each submission twice.",
    )
    a.p(
        "The two conditions with zero completions look very different to a release engineer. Old guidance converted 24 stops to accepted errors and produced no reverse transitions. All 27 workers who used an obsolete choice mentioned its missing source. Requiring review of every stated gap would avert every incorrect shipment in this comparison. It would also halt all 26 correct October submissions."
    )
    a.p(
        "We counted a fresh input token as one unit, a cache read as 0.1, a cache write as 1.25 and an output token as five. Relative to archive access alone, current handoffs cost 6.5% more on the reader side with full retention and saved 10.5% after expiry. Six sets of weights agreed on both directions. These are measures of inference resources. They exclude writing, verification and storage."
    )


def alternatives(a):
    a.head("Keeping the same words in the code", 2)
    a.p(
        "Does a separate store help when a team can maintain the same information beside the field? We repeated all 64 expiry jobs with Opus. Both copies received identical July explanations and October replacements. One kept them in m3m, the other as comments on the same six lines of the Python contract. The executable syntax and other tracked files matched at each step."
    )
    a.p(
        "Opus solved 64 jobs with comments and 48 with links. Both expired rules changed together in each of the 16 losses. The difference in accuracy was −25.0 points (95% paired interval −35.9 to −14.1). All 128 replies mentioned uncertainty. Thirty-four with links and six with comments explicitly asked for a check. The mean extra reader cost with links was 6,836 units (95% interval −1,613 to 15,285)."
    )
    a.p(
        "Thirteen of those losses lacked a recorded return of the current rules. Each read included several files. When a background note appeared first the hook could skip the contract. A separate read after the same type of grouped read recovered all six rules in a controlled replay with both client decoders. Three other workers received the rules but declined to rely on an unverified proposal. How the text arrives and its perceived authority can both matter."
    )
    a.p(
        "The 32 histories with an Opus worker in both linked conditions allow a check on repeatability. Completions went from 24 to 25, yet 13 jobs switched outcome. In 12 of those, only the successful worker received both rules before editing or stopping. On Cedar both workers saw them and asked for verification. One implemented them provisionally and the other blocked the export. This was a retrospective check. The later history added an empty July commit."
    )
    a.p(
        "In one inline session the contract and batch files were missing at submission. The adapter passed the hidden checks. Counting the session as failed leaves a difference of −23.4 points. The cause of the file loss is unknown."
    )
    a.p(
        "With full archives a simple query joining the account’s three names found every retained approval. In 64 matched jobs with Opus, supplying the query results at assignment and offering linked records with the usual search each yielded 64 completions. These comparisons assume an accurate registry or perfectly maintained comments. We did not measure the cost of sustaining either."
    )


def handoff(a):
    a.head("What the previous worker chose to preserve", 2)
    a.p(
        "We added a 64-job Astra comparison with no prior export rules. Across both clients, all 192 intake implementations passed all 101 checks. In the absence of earlier export records, Astra left a note in all 64 stores and Opus in none. Every Astra note was attached exclusively to the new intake file, absent on the export branch. Eighteen mentioned that October superseded July. None gave a complete current conversion."
    )
    a.p(
        "When given July records, Opus added intake guidance twice. It left all 192 obsolete rules in place, although 173 were visible in tool returns and every current replacement was in the request. Working with the older store cost an extra 2,172 weighted tokens per job on average. That measures the cost of encountering old guidance. No one completed an update."
    )
    a.p(
        "The 126 unchanged Opus stores and the two changed stores yielded zero measured transfer in both comparisons. For the latter two we ran four fresh readers. An agent can be diligent about documenting its own changes and still miss the specific obligation that will matter on another branch."
    )
    a.head("What changed when the worker implemented the rule", 2)
    a.p(
        "In a retrospective audit we read 974 new proposals from the release sessions. With complete archives and no prior summary, all 64 Astra workers linked all six approvals. No Opus worker left a new proposal in its 64 jobs. Only eight Astra jobs supplied all six rules in usable text. Giving even partial statements full credit raised that count to 44. For example, a list of rate codes could help a reader with access to its source while leaving a reader without it to guess which rate each code identified."
    )
    a.p(
        "All 64 workers with July notes and full source access produced correct code. Yet 53 left obsolete proposals, including 27 who added correct advice beside an obsolete instruction for the same field. We traced every such conflict to an ordinary link. All nine jobs with complete replacements used an update or a link that retired its predecessor. Workers chose the operation. We cannot attribute the outcome to the command alone or tell whether the conflicting proposals would harm a later job."
    )


def history(a):
    a.head("Public code and the opportunity to help")
    a.p(
        "Among 1,924 earlier and later pairs we judged 347 to carry a rule to preserve and 64 a decision to revisit. Those 411 relationships touched 245 of 952 later assignments across 37 projects."
    )
    a.p(
        "The choice of candidate mattered. In a retrospective check on the 127 requests that also had a separate review, selecting one earlier change found a decision on 30 requests. The calendar found one on 33. Only 17 requests overlapped. Of the 13 found by nomination alone, seven involved an earlier change outside the calendar. Six qualified but never surfaced. Together the reviews identified decisions on 258 requests across the full queue."
    )
    a.p(
        "Across both reviews we found 431 distinct pairs with a decision. The first contemporary clue was in the request for 71 pairs, the discussion for 15 and the checkout for 345. We could see the historical solutions. A clue that a reviewer can recognize in hindsight might be hard for a reader to find. A choice conveyed only in a private conversation could leave no trace at all."
    )
    a.p(
        "Where the checkout supplied the evidence, how close was it? We mapped 453 citations in 334 pairs back to the exact version a worker could read. In 265 pairs every cited line lay outside the scripted reads. In 54 the evidence was entirely in other files, including 46 supported by tests alone. These distances refer to the lines one assessor cited. A search could turn up another clue."
    )
    a.p(
        "With a pointer attached to as many as eight earlier locations, an ordinary read returned 25 of those 265 earlier references. Explicit lookup at the same locations returned 139. Each pointer gave a revision and a suggestion to check the tests. This left the work of recovering the actual rule to the reader."
    )
    a.p(
        "Those reads used locations we knew would change. We went back to all 952 openings with just the original issue title and body. A lexical search over 4.2 million code blocks returned the top three blocks on distinct paths for each job. Only 13 of the 334 pairs had a cited line among the hits. We also followed earlier discussions, citations, every commit responsible for a returned line and five recent changes to each file. Explicit lookup on the hits added 39 leads missed by both searches, including a first lead on 12 jobs. Automatic returns added none on this fixed set."
    )
    a.head("How much can deeper search recover?", 2)
    a.p(
        "We then reviewed all 2,522 candidate pairs from those files, including earlier releases found only through Git. After removing the initial history hits, explicit regional lookup returned 560 records. We judged 55 to carry a decision on 41 jobs. Twenty were jobs on which initial history had found no other decision in this review. All 55 were also in the file logs. The two deepest were 103 and 285 changes back. An index of files eligible for linking already included both."
    )
    a.p(
        "We ranked the eligible history of each job by the earlier discussion and patch. Allowing the same number of records as lookup returned for each job gave 558 records with a decision on 38 jobs. Thirty-one jobs were common to both lists. The three-job edge for lookup vanished on omitting JuliaSyntax. With a separate cap of three records per job, Git reached 53 jobs in 742 records and lookup reached 35 in 422. An empty result saves reading but can miss a useful lead."
    )
    a.p(
        "Across seven overlapping reviews, the first assessment of each distinct pair identified 532 decisions on 302 requests. Of 298 earlier changes involved, 112 recurred. In 166 pairs at least a year passed between release and later request. These are selected opportunities. All 532 had at least a clue in the contemporary request, comments or checkout. A private decision absent from the public record could elude this review entirely."
    )
    a.head("What should change when the code changes?", 2)
    a.p(
        "Age poorly distinguished what to keep. In an exploratory calculation, screening out releases at least 90 days old removed 230 of 347 continuing rules (66%) and 33 of 64 choices to reconsider (52%). Nineteen choices needed reconsideration in under 30 days. Even after a year, 69 later tasks had at least one continuing rule. This filters recorded relationships. Deleting records before search could also alter what else comes back."
    )
    a.p(
        "Reviewing a change involved a different tradeoff. We restricted Git attribution and m3m to the same earlier releases. Attributing the edited lines with ten lines of context on each side identified 53 of the 64 decisions to revisit in a list of 327 records. Following all m3m alerts on confirmed records identified 55 in 1,406. The union found all 64 in 1,496 records. All eleven additional decisions came from warnings already present before the change. A long list can contain important information while demanding repeated work."
    )
    a.p(
        "The same assessor repeated 57 of the original 64 revision judgments in a shuffled set. We also traced removed lines to earlier commits and reread all 145 direct overlaps. Substituting these readings changed the number of requests with a decision from 302 to 301 and the number of pairs needing revision from 77 to 89. The historical test scores are independent of these labels."
    )
    a.p(
        "One disagreement illustrates the limits of judging entire patches. An earlier change let a decoder retain unknown enum values when validation was disabled.",
        (
            "Dataclasses JSON Schema, support unrecognized enum values, pull request 110.",
            "support unrecognized enum values",
            "https://github.com/s-knibbs/dataclasses-jsonschema/pull/110",
        ),
        " The later patch kept this behavior but changed the check to handle optional fields.",
        (
            "Dataclasses JSON Schema, handling optional enum fields, pull request 135.",
            "handling optional enum fields",
            "https://github.com/s-knibbs/dataclasses-jsonschema/pull/135",
        ),
        " Both judgments make sense at the level of individual claims. Allowing every pair any of its observed judgments gave a range for the matched lookup advantage from one job behind to four ahead. This range leaves systematic errors unmeasured.",
    )


def decisions(a):
    a.head("Can the author tell at integration?", 2)
    a.p(
        "Qwen4 had an explicit invitation to save an explanation at one of up to eight locations. We retained the 31 releases without a location. On the other 867 it produced 677 skips, 180 format failures, one truncated response and nine valid saves. Of the 212 later jobs with a continuing rule, only six had even a potentially useful note. Only one had a fully supported one. Both the short read and a lookup of the same lines missed it. A wider request for the entire file recovered it. Discussion search already placed the original release first."
    )
    a.p(
        "The interface mattered. After seeing the replies, we admitted a command that used the menu label Site 2 in place of the number 2. This raised saves from nine to 29. Of the 20 additional records, 13 were supported, three overstated the evidence and four were wrong. Whole-file lookup now returned fully supported rules for three jobs. Two came from a single change to the way DevExtreme React handles renderers. We measured retrieval on paths chosen with hindsight. No participant used these records to attempt a repair."
    )
    a.p(
        "Did the model anticipate which changes would matter? We compared the scores for starting a reply with SAVE or SKIP. SAVE ranked higher on nine releases. Only three of them were among the nine accepted saves. The original replies were sampled, and a valid save requires an entire command."
    )
    a.p(
        "Of the 697 releases with five later assignments and at least one possible link, 95 had an identified rule worth preserving within those five visits. In comparisons within a project, the model gave the higher relative SAVE score to the positive example 57% of the time, counting ties as half. A simple count of past releases touching eligible files scored 60%. Weighting projects equally gave 56% and 50%. Some apparent negatives may have gone unreviewed."
    )
    a.p(
        "For a separate placement test we supplied the start of a save command on every menu. We measured which location the model preferred and successfully linked pointers at 863 of 867 chosen locations. Of 609 menus with multiple choices, just 158 yielded the same winner under every rotation. Regional lookup reached 119 of 347 pairs worth preserving, against 106 expected for a uniform draw and 193 achievable by choosing one location per release in hindsight. The model’s choice stayed ahead of the uniform expectation when we omitted each project in turn."
    )
    a.p(
        "Changing how the reader looked had a larger effect. Ordinary reads reached 21 of those pairs among 60 returned records. Regional lookup returned 522 leads for the 119 hits. Asking about the entire file reached 311 among 1,635. Each pointer identified a past change. A worker still had to work out its implications."
    )
    a.p(
        "Could delayed feedback teach better placement? Only 90 of 867 releases supplied a case where one site returned a continuing decision and another missed it. In an exploratory replay, we fit a linear ranking model at each integration using completed examples from other GitHub owners. The model gained ten matches over Qwen4 and lost 19. With discussion search included, it covered 163 later assignments against 164 for Qwen4. Removing one influential project from training and evaluation reversed the ranking. This was a test of location choice under unusually rich feedback. We kept Qwen4 fixed."
    )
    a.head("A counterexample that was easy to grade badly", 2)
    a.p(
        "In December 2020 an Argo Workflows fix checked for a leading hyphen after shortening a label.",
        (
            "Argo Workflows, earlier correction to the creator label, pull request 4643, December 4, 2020.",
            "earlier correction to the creator label",
            "https://github.com/argoproj/argo-workflows/pull/4643",
        ),
        " A subsequent change trimmed punctuation before shortening. All three regression examples passed even though taking a suffix could expose a new hyphen.",
        (
            "Argo Workflows, subsequent change to the same helper, pull request 4881, January 14, 2021.",
            "subsequent change to the same helper",
            "https://github.com/argoproj/argo-workflows/pull/4881",
        ),
        " In an isolated Go check the change failed on 16 of 192 targeted inputs. The previous helper failed on eight. A final trim after taking the suffix passed all 192.",
    )
    a.p(
        "Qwen4 reviewed the flawed and corrected versions separately. We asked for a concrete example with any rejection. With an explanation of the hazard it gave the right two verdicts on 38 of 160 paired draws, yet never supplied a valid witness in those pairs. Showing the older change yielded two verified successes. Both provided English descriptions in the input field. The sentences triggered the defect when processed as data. The examples they described did not. A reward based solely on the executable result would give credit for both. These draws concern a single selected review."
    )


def public(a):
    a.head("What workers did in real projects", 2)
    a.p(
        "On 59 full checkouts, Opus solved 49 tasks with the portfolio of earlier pointers and 48 without. Five jobs had no eligible earlier release, so we shared the same run across copies. The inherited condition used 5.8% more weighted tokens on average. Both preserved all 1,522 tested obligations from earlier releases. These were recurring checks on 53 jobs."
    )
    a.p(
        "We examined all 614 eligible combinations of earlier release and later job. Sixty-two earlier decisions merited consideration across 24 jobs. We located evidence for 55 in the code, six in the request and one in the discussion. Every one of the 24 readers received a relevant pointer before editing. Only six received one that stated the relevant distinction. Delivery, specificity and novelty have separate denominators."
    )
    a.grid(
        "Table 4. Changes in passing repairs with Opus",
        ["Comparison", "Jobs", "Gains", "Losses", "Points", "Interval"],
        [
            cells("Pointers vs. empty", "F", 2),
            cells("Note vs. base packet", "strong-archive", 2),
            cells("Note vs. earlier excerpt", "strong-source", 2),
        ],
        [2.13, 0.5, 0.61, 0.64, 0.65, 1.97],
        "The first row uses the full checkout and a 95% interval. The other rows use a fixed prompt with known edit locations and 97.5% intervals. Each comparison scores the same jobs twice. The rows overlap.",
    )
    a.p(
        "With edit locations supplied, Opus solved 117 of 167 with the base packet, 117 with the Qwen4 note and 114 with the earlier excerpt. The 112 changes in patch text between base and note included only 14 changes in verdict. Equal project weights moved the estimated effect from zero to −2.10 points. Five of seven gains came from SymPy."
    )
    a.p(
        "One assessor reviewed the earlier excerpts and notes with the repair grades concealed. In 133 cases the earlier source contained a relevant point already visible to the reader. Only two contained a clearly additional detail, and only one passed that detail on. Neither repair passed in any version. A note could still draw attention to a fact the reader already had."
    )


def repeats(a):
    a.head("Would the same reminder help again?", 2)
    a.p(
        "A rule for writing useful notes seemed within reach. When a note restated a relevant constraint, it gained six repairs and lost none on 45 jobs. A note about a related mechanism gained none and lost five on 62 jobs. We chose this comparison after seeing those scores. The apparent advantage for restating a rule was 21.4 points."
    )
    a.p(
        "We repeated both conditions three times on all 107 jobs. We verified every request against its original digest. The reported Opus model stayed constant. Claude Code changed from 2.1.354 to 2.1.357 between studies. The gap reversed in each fresh round. Across the repeats, restatements lost 4.4 points and related notes gained 3.8. The difference was −8.2 points (95% Welch interval −17.5 to +1.1, averaging within job). The proposed rule failed its first test."
    )
    a.p(
        "The note won 17 times and lost 16 in 321 fresh pairs. How much might a new draw alone change? For every job and pair of rounds, we compared responses to the same prompt across rounds, then switched prompts across those rounds. This estimates the mean squared difference in success probabilities if draws are independent and stable within job and prompt.",
        37,
    )
    a.p(
        "Verdicts differed 42 times in 642 comparisons with identical prompts and 64 times in 642 with different prompts. The comparisons share responses. The excess was 3.4 points (descriptive 95% interval across jobs −0.2 to +7.0). With jobs and answers held fixed, only 1.2% of within-pair label shuffles yielded a difference at least this far from zero. We chose this diagnostic after collection, before seeing repeat grades. Three jobs where the note won all three rounds accounted for 18 of the 22 excess disagreements."
    )

    repeats_example(a)


def repeats_example(a):
    a.p(
        "Consider a request to display units in an xarray overview.",
        (
            "xarray, “Feature request: show units in dataset overview,” issue 2773, and linked pull request 4248.",
            "Feature request: show units in dataset overview",
            "https://github.com/pydata/xarray/issues/2773",
        ),
        " All four base answers edited labels. With the note, all four used a hook to display custom arrays and passed the remaining width. Adding the hook to the original base repair passed with the correct width and failed with a fixed large width. The note named the right function and mentioned width, but misstated how one backend had worked. Neither prompt supplied the hook name. The note may have directed attention to the right place without providing the missing interface.",
    )
    a.p(
        "A prior assessment had identified a specific point in each relevant source with the repair grades hidden. We then examined all 33 fresh pairs with different verdicts. Only two failures clearly turned on that earlier point. The note lost both. We left five open, including the three xarray splits where a test required both the hook and the width. This reading used the outcomes and cannot identify the model’s reasons."
    )


def local(a):
    a.head("The local reader had trouble submitting an edit", 2)
    a.p(
        "In 823 of 978 calls with the original Qwen4 settings the model exhausted its generation allowance without returning visible text. Each condition had two draws on 167 jobs. Of 334 pairs comparing note with base, only 26 contained two applicable edits. On those pairs the note gained two passes and lost two. On the full denominator it gained twelve and lost nine."
    )
    a.p(
        "The direct response setting produced text in all 489 calls, including 93 that reached the limit. The parser could apply 244 responses. A second evaluation reproduced the grades on all 237 distinct edits. With the base packet, changing the settings on the first seed increased applicable edits from 24 to 87. The number of complete solutions changed from twelve to thirteen."
    )
    a.grid(
        "Table 5. Qwen4 repairs with a summary of an earlier change",
        ["Setting", "Comparison", "Note", "Other", "Points", "97.5% interval"],
        [
            ["Low", "Base", "27/334", "24/334", *cells("", "local-archive", 2)[4:]],
            ["Low", "Excerpt", "27/334", "29/334", *cells("", "local-source", 2)[4:]],
            ["Direct", "Base", "19/167", "13/167", *cells("", "direct-archive", 2)[4:]],
            ["Direct", "Excerpt", "19/167", "19/167", *cells("", "direct-source", 2)[4:]],
        ],
        [0.81, 1.22, 0.84, 0.84, 0.79, 2.00],
        "Fractions count passing attempts. The 167 jobs carry equal weight, with both seeds averaged within job for Low. Identical inputs share one answer per seed. The direct setting was added after observing truncation.",
        aligned="llrrrr",
    )
    a.p(
        "Against the base, the direct reader gained 14 jobs with the note and lost eight. Seven gains and six losses involved two applicable edits. The remaining seven gains and two losses involved just one. The note itself could affect whether an edit was submitted. We retained every pair. Aggregate reward here is a weak guide to whether a model learned to use earlier evidence."
    )
    a.p(
        "What could a learner infer from two draws on the same prompt? At low effort in the handoff condition, neither draw passed on 150 jobs, both passed on ten and one passed on seven. All seven failing draws hit the limit without returning text. Six of the seven pairs had a note and one reused the base after an abstention. We saw no pair of applicable edits with different verdicts under this condition. Two seeds cannot establish that any job is always solved or always missed."
    )


def triage(a):
    a.head("When the current discussion supplies a choice")
    a.p(
        "A SymPy issue described an incorrect expansion with a negative number of terms. A reply asked whether the input itself was an error.",
        (
            "SymPy, comment on negative series orders, issue 26856, July 25, 2024.",
            "comment on negative series orders",
            "https://github.com/sympy/sympy/issues/26856#issuecomment-2249131808",
        ),
        " Two attempts with the issue, code and search tried to correct the result. An implementer given the dated discussion and another given a handoff from it both rejected the input. Each passed. The proposed behavior was still an open question at triage.",
    )
    a.p(
        "We included all 114 jobs with comments available before the pull request opened. The 485 comments spanned eight projects. We observed 75 passing repairs with the new base, 85 with the full discussion and 85 with a new Opus handoff written from that discussion. Each job had a fresh set of readers. In five cases the writer abstained and the note condition used the matching base response."
    )
    a.grid(
        "Table 6. Passing repairs after issue triage",
        ["Comparison", "Jobs", "Gains", "Losses", "Points", "97.5% interval"],
        [
            cells("Handoff vs. base", "triage-archive", 2),
            cells("Handoff vs. discussion", "triage-source", 2),
        ],
        [2.13, 0.5, 0.61, 0.64, 0.65, 1.97],
        "Both conditions include search results. The added text came directly with the issue. This tests transfer across sessions for one request. It bypasses the m3m client and voluntary retrieval.",
    )
    a.p(
        "The paired t test against the base gave p = 0.018. The exact test gave 0.031, above the adjusted cutoff of 0.025. Five projects favored the note and three tied. Flipping the signs of whole projects gave 0.0625. All 288 distinct applicable edits had consistent grades in two runs. Repeating the identical base prompt from the earlier study gained five jobs and lost seven."
    )
    a.p(
        "The strongest alternative was simple. The issue number already locates the discussion. Adding it directly gained 15 repairs and lost five against the base. On the 80 issues with specific implementation proposals the note gained eleven net repairs. On the other 34 it lost one. The two additions exchanged six wins each. These results support delivering context about the active issue but give little reason to pay for a separate summary on every job."
    )
    a.head("From a comment to a test result", 2)
    a.p(
        "One assessor nominated a point per discussion, then checked the historical fix and tests, then evaluated the handoff. We fixed these judgments before opening the new repair grades. Of 102 discussions with a new point, the note conveyed 92 clearly. Fifteen points conflicted with the solution or tests. Faithful reporting alone could preserve the wrong advice."
    )
    a.p(
        "Forty-five discussions clarified a choice visible to callers. A historical test enforced the distinction in 24. We wrote a narrower program for each, calibrated on the starting and accepted trees before opening participant grades. The base passed 15, with one more uncertain. Both additions passed the same 20. Each gained six and lost one. Five gains and the loss also changed the whole repair outcome."
    )
    a.p(
        "Knowing the outcomes, we froze 23 code interventions and tested each twice. Adding the implicated choice to the five failing base edits repaired four. Removing it from all ten corresponding winners broke every one. In the fifth case accepting the proposed keyword alone still left the code unable to handle an unknown enum value.",
        (
            "Dataclasses JSON Schema, discussion of enum validation, issue 109, October 17, 2019.",
            "discussion of enum validation",
            "https://github.com/s-knibbs/dataclasses-jsonschema/issues/109#issuecomment-543166750",
        ),
        " Four other interventions in a Hypothesis case failed because our edit referenced a function outside its scope. We kept those failures. Changing code can identify why tests pass. It cannot tell us why a model chose that code.",
    )
    a.head("What repeated use would need to buy", 2)
    a.p(
        "Relative to sending the discussion, the note saved the reader 785 input-equivalent tokens on average. The writer used 5,218. For a single reading, the extra cost was 4,433 with a paired 95% interval of 3,975 to 4,891. At the observed means, seven comparable readings would cover one writer. This projection ranges from four to fourteen readings under the six token weights. We observed only one use per issue."
    )
