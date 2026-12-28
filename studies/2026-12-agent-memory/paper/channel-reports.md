# Which decisions did someone carry over from another channel?

## A gap in our evidence

When someone explains a decision made in a meeting, a project can acquire a searchable record of a discussion it does not host. The discussion might itself be searchable elsewhere. Our [audit of questions](intent.md) started from people expressing uncertainty. The [citation audit](returns.md) started from a successful reference to the past. Neither looked directly for this act of writing something down. We have seen both results, read parts of these histories in several other studies and checked their sizes. We have not run this screen on them. No coding sessions, scores or enrollment decisions change.

## Two observed populations

Use all 33,434 public issue and review messages through integration in the 2,902 dated assignments, with the original latest version and submission cutoffs. Independently include all 117,716 first-parent commit messages dated from 2021 to the available tip of each of the 78 projects. Use UTC committer time, including the available part of 2026. These populations can overlap. A merge message can copy a pull request. Show separate denominators and count distinct tasks and projects. Never add their counts together to estimate a frequency of decisions.

Use body text after [masking](../paper_lab/intent.py), without visiting linked conversations or recovering removed information. Keep the existing SHA-256 and line numbering for the issue and review messages. Use Git message bodies with carriage returns removed. Apply the same masking and check tip, commit order and time against the [frozen inventory](citation-frame.jsonl). Keep raw text and reading cards outside the evidence archive. Preserve links to the public messages themselves, source digests and offsets of matched phrases.

## Wording and judgments

Use the [fixed English expressions and ordering](../review/channel_frame.py). They cover named services and channels, meetings and private exchanges, and references to a discussion or agreement without specifying its venue. From each population read all matches up to 3,072 and 256 messages without a match, sampled by ascending digests of the URL with the respective prefixes. Mix the populations and controls. Show 500 characters before and 600 after each matched phrase, merging overlaps. Show the first 1,000 characters for controls. Show message type and line numbers. Withhold identifiers, other messages, tool results and any code outside the body. Preserve a line and a short explanation for every possible positive. Read shortened messages in full whenever their meaning is uncertain.

* **R** reports a specific technical choice or constraint from a conversation in another venue and gives a reason for that choice. The repository and its issue and review threads all count as the same venue. The report must make clear what to do or expect and why. The reason can explain the choice without itself being quoted from the conversation.
* **S** supplies the choice or constraint from such a conversation without an explicit reason. A specific instruction with an identified source can qualify even if the code has yet to land. A proposal presented as open does not qualify.
* **P** reports a relevant outside conversation or points directly to it without a settled, specific choice. Include unresolved proposals, feedback and statements that a discussion took place. A general link to a chat service or an invitation to talk does not qualify.
* **U** indicates a possible report for which the conversation, venue or attribution is unclear. Include references to a prior discussion that do not distinguish the project conversation from an outside one. A bare statement of agreement with the preceding message is insufficient.
* **N** covers everything else. Examples include the software handling email, an automated reminder, future plans to meet, a direct reference to an issue or review in the same repository, technical use of a word and unrelated small talk.

Record the first qualifying point in each message, giving R or S priority over P, and any clear report priority over U. A repeated template, hyperlink alone to a generic channel or quoted invitation has no priority. Distinguish meetings or synchronous speech, text chat, mail, another identified venue and unspecified venue. Count explicit statements that the exchange was private or took place offline separately from membership of a named service. A chat service need not be private.

## Consistency and scope

Reread every non-N plus 128 N messages selected by hash in a separate mixed order with the first answers hidden. Use the entire masked message. The primary count requires R or S on both readings, with the same substantive point confirmed on checking the context. Preserve disagreements, including findings on the negative sample. Report all first and second labels, channel and explanation agreement, project concentration, and how often the first reading had only part of the body. The same AI assessor can remember examples. This is a consistency check.

Freeze the isolated readings before following the reports to other artifacts. Investigate whether the specific choice and its reason were expressed elsewhere in the available record, with the exact search scope fixed before opening the linked material. Preserve duplicates and ambiguous cases. Limit any claims of absence to named, inspected material. The screen misses unmentioned decisions, other wording and discussions that never reached either collection. Even an explicit report of an offline decision cannot tell us who could have consulted the original channel, how long it survived or how much work the public record saved.
