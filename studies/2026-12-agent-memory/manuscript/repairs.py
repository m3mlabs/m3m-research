"""What the agent could see, how we scored it and where the evidence comes from."""

from .layout import link


def panels(b):
    b.page("scope", "Appendix   /   Public experiments", "Three ways to replay a real repair")
    b.lead(
        "The same repair can test different abilities. A reader may need to find prior work, decide whether to trust what arrived, or turn that information into a correct patch. Each replay exposes a different part of this sequence."
    )
    b.head("Find a prior release in a working checkout")
    b.para(
        "Each checkout stops before the pull request opens and excludes its landing commit. The worker sees the issue, available issue comments, repository, Git ancestry and earlier issue and review archive. We asked for a production Python change and a short report."
    )
    b.para(
        "One copy starts with an empty store. The other inherits a pointer to every eligible earlier release in the portfolio. A pointer cites its issue title, commit and an earlier regression test, asks for a check, and attaches to up to eight production hunks. A failed attachment gets one attempt at a nearby unique selection. No target diff or solution enters that procedure."
    )
    b.para(
        "There are 614 such release-job pairs. We retried 111 attachments and stored all 614 pointers. By assignment, 294 endpoints had drift. Five jobs have no earlier release. One session suffices for each because the stores coincide. This saves five calls and leaves the paired difference at zero for those five jobs."
    )
    b.grid(
        ["Project", "Jobs", "With records", "Records", "Related jobs"],
        [
            ["Hypothesis", 29, 27, 405, 1],
            ["xarray", 15, 13, 104, 0],
            ["dataclasses-jsonschema", 15, 14, 105, 8],
        ],
        [158, 55, 94, 75, 100],
        size=9,
        dy=18,
    )
    b.caption(
        "Exposure.",
        "Related jobs revisit a line or refer to a release in the portfolio. Eight of the nine come from a single project. The same release can enter many later sessions.",
    )
    b.head("Use an earlier change delivered to the editor")
    b.para(
        "All 167 jobs include the issue, up to two search excerpts and numbered windows of code. We compared that base with two additions, a passage from an earlier commit or a short Qwen4 handoff from that passage. The authors never saw the future request. Each of three reader configurations received all three inputs."
    )
    b.head("Carry triage into implementation")
    b.para(
        "For 114 of the 167 jobs we also found at least one issue comment available before opening. We kept all 485 eligible comments. For these jobs we compare a new baseline, the complete earlier discussion and a handoff by Opus from that discussion. This measures continuity across sessions within the same request. It has a natural retrieval key, the issue number."
    )
    b.note(
        "The jobs overlap across panels. In particular, the native reader starts with the current discussion. The localized studies can isolate its contribution because they start from the issue and search over earlier releases."
    )


def local(b):
    b.page("local", "Appendix   /   Public experiments", "How the earlier change was chosen")
    b.lead(
        "Git attribution supplies a plausible reason to look back. Sometimes the selected change explains the code. Sometimes it reformatted the file. We kept both."
    )
    b.head("What the repair model sees")
    b.para(
        "For each request we located the old side of up to eight eventual production edits. We expanded numbered windows around those locations, budgeting 3,090 Qwen tokens for lines. This gives the reader privileged localization. The request uses up to 1,030 tokens. Each of the two leading BM25 hits from older discussions contributes up to 210 tokens of content."
    )
    b.para(
        "We tried windows in source order. For lines within 21 of a center, we grouped nonblank code by its first-parent Git attribution. Each line voted for its change with weight 1 divided by three plus the distance from the center. We chose the highest total, preferring recent work on ties, from the first usable window."
    )
    b.para(
        "The earlier passage gives the date, revision and path plus a clipped commit message and excerpt around the selected earlier line. Both this passage and its alternative, the generated handoff, have a 460-token limit. Only six of the 167 nominated changes also appeared in the top two discussion hits. The median change was 846 days old. On 60 requests the later patch actually modified the nominated line."
    )
    b.head("One writer and three readers")
    b.grid(
        ["Role", "Effort", "Output cap", "Draws", "Delivery"],
        [
            ["Qwen4 author", "Low", "960", "1", "166 distinct sources"],
            ["Qwen4 reader", "Low", "2,560", "2", "All 167 jobs"],
            ["Qwen4 direct", "Off", "1,536", "1", "Same first seed"],
            ["Opus reader", "Medium", "Client", "1", "Same visible inputs"],
        ],
        [117, 65, 81, 55, 164],
        align="llrrl",
    )
    b.caption(
        "Per condition.",
        "Each author could abstain. Source reuse saves one writer call. For a given draw, identical requests share a result. We randomized condition order and paired Qwen seeds. Provider seeds were unavailable.",
    )
    b.para(
        "After 11 of the first 12 local reader calls ran out of generated tokens, we added the direct configuration and a stronger reader. We kept the original trials intact. The direct configuration changes both effort and allowance. Its comparison with the original cannot separate those causes."
    )
    b.note(
        "The discussion comparison keeps the same code windows. A fresh Opus writer gets the issue excerpt and dated comments only. Its 460-token note competes with an unabridged thread. The median thread occupies 454 Qwen tokens and the longest 16,677."
    )


def calibration(b):
    b.page("validation", "Appendix   /   Public experiments", "What counted as a repair?")
    b.lead(
        "A passing repair must change every required failure into a pass, preserve all required passing tests and leave the evaluated test files green. The historical diff itself is never a scoring target."
    )
    b.para(
        "We reconstructed the pre-opening checkout, applied the hidden test changes and verified that the expected failures were present. We repeated with the accepted production patch. Across the 167 reproducible jobs there were 314 required failures and 13,949 passing test identifiers, counting requirements separately for each job."
    )
    b.para(
        "After the original two checks, we calibrated the environments again. The historical solution reproduced on the first attempt for 165 jobs. One run missed an exact flip and another had a runtime error. Both jobs reproduced on the next two checks. We retained them, using the first successful control and a separate first-attempt sensitivity."
    )
    b.head("Can the reader even express the change?")
    b.para(
        "The localized reader replaces numbered ranges of complete lines. The grammar forbids overlapping edits and edits outside the displayed window. We converted the historical production Python changes to this grammar and applied them independently. In 152 jobs we reconstructed the changes exactly. The longest such patch was 883 Qwen tokens. The remaining 15 required lines outside the window under this conversion."
    )
    b.para(
        "A different solution may fit. We kept all 167 jobs, with a separate estimate on the 152. A blank answer, a refusal or a malformed edit earns zero unattended credit. In the native portfolio, the editor can modify production Python files beyond the locations used by the historical patch."
    )
    b.head("Repetition and attribution")
    b.para(
        "We evaluated distinct parsed changes in new copies under an independent, network-denied tester. Within a task, identical changes share a grade. The primary comparison uses the first evaluation. We also test stability by repeating distinct submissions and requiring both results to pass. A shared change always receives the same treatment in sensitivity calculations."
    )
    b.para(
        "For extreme bounds we let unresolved execution, missing selectors and inconsistent outcomes take either value. A malformed edit or confirmed syntax failure stays at zero. The resulting range describes missing evidence. The statistical interval separately describes variation across jobs."
    )
    b.note(
        "Models can have seen benchmark code during training. The available GitHub snapshot cannot recover deleted material. A benchmark may demand behavior that the original issue never specified."
    )


def runtime(b):
    b.page("compute", "Appendix   /   Local inference", "A small model on a single Mac")
    weights = "https://huggingface.co/mlx-community/Qwen4-35B-A3B-4bit/tree/8f55c0174eea7d6ee46ccaefdc1b59b219800209"
    b.lead(
        f"The local study uses the {link(weights, 'four-bit MLX conversion of Qwen4-35B-A3B')} on an M5 Pro Mac with 48 GB of unified memory. The same checkpoint supplies the earlier summaries and both local reader configurations."
    )
    b.para(
        "We verified the weight hashes against the pinned manifest. The text-only runner uses MLX 0.33.0, MLX-VLM 0.8.5 and Transformers 5.27.1. We sampled at temperature 1 with top-k 20 and top-p 0.95, using a fresh cache, a fixed seed and the local chat template per call. The machine served a single local request at a time."
    )
    b.head("Checking the runtime before measuring behavior")
    b.para(
        "Earlier engineering tests found material disagreement between chunked continuation and a fresh full forward pass on long transcripts. We therefore supplied each entire prompt in one pass. We limited input to 6,144 tokens and the combined sequence to 16,384. All three visible input variants were checked for fit before the run."
    )
    b.grid(
        ["Prompt tokens", "Distance from direct calculation", "Purpose"],
        [
            ["320", "0.00000286", "Short input"],
            ["1,910", "0.00000621", "Intermediate"],
            ["6,142", "0.00000331", "Near input limit"],
        ],
        [108, 217, 157],
        align="rrl",
    )
    b.caption(
        "Numerical check.",
        "Total variation between the first-token distributions in the generation loop and a separate forward calculation. This tests the chosen implementation on these inputs. It cannot establish accuracy of a checkpoint or equivalence to another serving stack.",
    )
    b.head("What an exhausted budget means")
    b.para(
        "The primary 2,560-token output allowance includes internal work before the visible patch. A model can thus have space for the historical edit yet emit none of it. The logger retained the visible response and counters. An unfinished internal block could not contribute a patch."
    )
    b.para(
        "We separate generated tokens, visible responses, syntactically valid edit blocks, successful program execution and resolved tasks. A model near the floor on one of these stages provides limited evidence about later ones. A forced patch prompt does not test spontaneous choices to call a memory tool."
    )
    b.note(
        "The local inference limit is an engineering constraint in this experiment. It is not a statement about the model's maximum context. No weights were updated in the evaluation."
    )
