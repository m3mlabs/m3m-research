# When did a developer ask what an older choice meant?

## What we can observe

Our [inspection of commit messages](returns.md) starts with developers who were able to cite the past. A useful complement is to find people explicitly uncertain about it. We have seen the article results, many earlier issues and reviews and aggregate counts from the Git audit. The native issue comparison is in progress. We have counted discussion records by type and length, without running this screen. No participant call, change to a repair, or change to a planned comparison follows from this reading.

Use all 2,902 distinct matched assignments in [the original dated pool](../replay_lab/timeline.py), including timing conflicts for the earlier checkout experiment. For each assignment take every available issue body and comment, pull request description and comment, review and inline comment as of integration, including the assignment itself. Follow the event version and user-account rules of the original pool. Count a version at the latest of creation, edit and review submission times. Retain the seven assignments marked partial. The available texts comprise 33,434 unique event URLs in 72 projects. A user account may be automated. An edited-away, hidden or off-platform discussion can be invisible.

## Select on wording alone

Search each body in English. Match whole words or phrases disregarding capitalization, normalize spaces and apostrophes and keep quoted material for inspection. Include why, rationale, intentional or intentionally, intended, on purpose, by design, historical or historically, reason for, reason behind, reason to, any reason, reason why, remember, recall, forgotten, forgot, previously decided, original decision, originally, legacy, git blame, git log, git history, does anyone know, do you know, anyone remember, supposed to, backwards compatibility and backward compatibility. Freeze the expression before viewing hits. Use the message body even for the issue. Keep the title out of the screen.

Read all matching events up to 3,072, sampling by ascending digest of `intent|URL` if there are more. Independently sample 512 nonmatches by `quiet|URL`, irrespective of size or source. Use SHA-256, UTF-8 and the full event URL in its original case throughout. Shuffle the combined set using `mix|URL`. Show the type and the body around all matches, from 380 characters before to 500 after, joining overlaps. For nonmatches show the first 880 characters. Suppress account names, personal metadata, link tokens and mail footers. Keep the line numbers. Flag shortening. Expand the current event where necessary and check every tentative positive against the complete cleaned event. Do not display later replies or participant outcomes in the first reading.

## What counts

Measure an explicit question or statement of uncertainty about an existing choice, including its purpose, contract, intention or continued necessity. Someone can ask what older code is meant to do without knowing that a decision exists. The event must concern an implementation, configuration, convention, test or behavior already in use, or an earlier agreement that predates the work under discussion. Retain a question answered by its author if it reports a genuine prior uncertainty. Classify once by the earliest qualifying point. Preserve the first reading and record short reasons and source lines for possible positives.

* **R** asks for the reason, origin or continuing constraint behind an older choice.
* **I** asks whether a pre-existing behavior was intentional, contractual or a bug, including whether a specific current default is the agreed one.
* **M** questions or explicitly forgets an earlier agreement or previously settled plan.
* **U** might qualify but age, meaning, attribution or project is uncertain.
* **N** otherwise.

Exclude questions about the submitted change alone, requests to choose a new policy, assertions of intent without uncertainty, mechanical debugging, how to use the system, why a current run failed, ordinary reviews of new work, rhetorical suggestions and repeated quotations. A bare question about what a system should do requires evidence that the author is asking about existing intent. A report of uncertainty alone says nothing about whether it was easy to resolve.

Mix all positive and uncertain items with 128 first negatives by lowest `recheck|URL`. Use `again|URL` order. Reread the current events in full with the first ratings withheld. Give positive, uncertain and changed decisions a brief explanation. Retain the first ratings, the overlap and the union. This is one assessor and a selected repeat. No estimate of agreement between people is possible.

## Follow a question forward

For the union of positive and uncertain readings inspect the complete event in context and trace the specific issue through the available discussion. Keep retroactive corrections separate and cite each. Use one entry per distinct request about an older choice in an assignment, keeping the earliest occurrence. A reply, quotation or restatement of the same question does not create an additional request. Permit more than one question in an assignment if separately identified by the readings. Restrict the primary account to clear cases on both readings confirmed in context. Report a broader count and the reasons for exclusions.

Separate an earlier **reason or decision recovered**, a **new explanation of present behavior or a new resolution**, an **explicit disagreement or continuing uncertainty**, and **no observed resolution**. Give a citation to the most informative answer or explicit conflict, including a reply in the original event. Do not infer agreement or correctness from a merge. Code how a past reason was supported, distinguishing an explicit link or citation to an existing source, personal recollection, current implementation or an answer without an identified basis. Record concrete reports of a search, a missing source or an explicit cost. Evidence of absence requires a statement about a missing record or failed search. No reply in our extract is insufficient. Do not infer that a linked record was available before the question from its mere mention.

Count the screened documents, assessed events, unique changes and projects, distinguish issue from review, include omissions of major projects and preserve all ambiguous cases. The control sample checks for missed wording only in the material read. Give observed lower counts with the whole denominator. No claim about the prevalence of lost knowledge, the author’s private beliefs, or causal benefits to these developers or to an agent is warranted.
