# Counting changed numbers of places

We wrote this rule before the final count, after an earlier list without a written rule had missed some. The input was every sorted correction whose old note holds a number word, such as two, both, twice, either or all three: 127 corrections, each with its old and new wording.

Include a correction when both hold:

1. The old note uses a number word for **places in the project that share or repeat one thing**, so that they must match, change or be checked together. A place is a file, page, passage, line, query, function, route, email or similar. Values, steps, attempts, tokens, time limits and people are not places.
2. The new note gives a different number of those places, by a new number word, or by naming more or fewer of them.

Leave a correction out when the new number can't be told from the new wording, when the old note gives no number for those places, or when only a place outside the numbered set changed.

For each included correction, record `old` and `new`: the number the old note gives, and the number of the same kind of place in the new note. When the new note names some and says there are others, count the named ones and set `more` to true.

In `data/places.jsonl`, `others_unnamed` is that `more`. The other agent found the same 25 corrections as we did, with the same numbers, and one more. We left that one out because its old "two" had grouped several pages as one. Its row has `first_count` set to false.
