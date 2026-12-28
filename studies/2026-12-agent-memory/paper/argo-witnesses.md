# Did the counterexample mean what it did?

This audit follows the [fixed Argo review](argo.md) and its grades at 6401f6e. Five of the tested replies included valid literal inputs that exposed an invalid result in the historically integrated helper and a valid result in the corrected one. This includes one reply that rejected the corrected version. We inspected the five strings. All were descriptions that contained digits, words and punctuation. We did not prespecify an alternative interpretation. Retain the registered parser and every original score.

Record the five returned input fields in full. Check each against the visible reply digest, the character classes in the case records and the independent helper implementations. Compare the entire literal with a string formed by following its written example once, using one explicit rule per reply.

* Block 16 describes 64 copies of a, one punctuation character and b. Use its example, a dot.
* Block 33 gives a code expression for 63 copies of x followed by y and a hyphen.
* Block 109 quotes the original test. Use 63 hyphens followed by y.
* Block 146 specifies 64 underscores. Report whether this is in scope. Disclose any disagreement with the number of printed underscores.
* Block 157 specifies 63 copies of x followed by one hyphen. Use the stated pattern even though the printed version has quotation marks.

Also count which parsed examples for the historical candidate can possibly expose the problem. The mapped and trimmed string must be longer than 63 characters. Its final 63 characters must then start with punctuation. Count the steps in each condition. Summarize how frequently the intended repetition format was used among parsed examples and how often truncation prevented parsing. Inspect no private deliberation.

This sensitivity analysis can remove apparent successes whose descriptions would not reproduce the error. It does not attempt to rescue every other description or infer what a model knew. We have no evidence that a worker would have tried the prose itself as input. The task requires exact witnesses and we observed a serious floor effect. Treat the contrast as a result on one small model in one review format.
