# A comment carried across two policy changes

The [static check](kiota.md) revealed a long-lived comment promising that responses are replaced with a single empty 2XX. At [4748](https://github.com/microsoft/kiota/pull/4748) the generator reduced responses. [5028](https://github.com/microsoft/kiota/pull/5028) moved the replacement into a visitor. [5118](https://github.com/microsoft/kiota/pull/5118) removed the replacement. [5842](https://github.com/microsoft/kiota/pull/5842) introduced a narrower filter. We found the comment at all these points and the pinned tip. Spot checks identified the relevant test lines. We have not followed every intervening snapshot or tried the product on these placements.

## Trace the full interval

Inspect the generation service, visitor and generation tests at every first-parent step from 4748 through the tip. Follow the phrase and line, literal replacement, later cleanup, test expectations and missing files. Check the spelling and date of the extension from the other Kiota example against the declared dependency at the issue opening. These are static observations. A phrase in an earlier conversation may have been a proposal only. A statement can become inaccurate even when no part of the original text changes.

## One diagnostic with full hindsight

Under m3m 0.1.2 use the full checked Git tree in a private local checkout at each integration, the preceding parent and the pinned tip. Keep native hooks disabled. Use only the operator-controlled Git and CLI, with fresh isolated homes and stores. This replay is retrospective and has no power to estimate rates. Its purpose is to separate what a user might see after overlooking a change from what can happen after maintaining a record.

Place the same statement about the plugin policy and its source in separate stores at 4748. Try the line in the comment, the implementation line that replaces responses, the first changed assertion on the result count, and all three together. No substitute for refused placements. Keep these histories separate. For each placement continue two branches.

* Leave the confirmed statement in place. No acknowledgments or repairs.
* Replace it at 5028 and 5118 using the same placement rule with the new line locations. At 5028 preserve the claim. At 5118 use the new rule, with the visitor line setting the default description instead of overwriting responses. At 5842 use the line selecting error responses and state the narrower rule. Keep the link to the obsolete comment as a warning to inspect it. Use `link --replaces` and confirm. The operator is told to act at these integrations even if no warning appears. This requires three checks and three successful replacements to sustain a complete history. It does not modify any files.

At each parent measure direct lookup at each of the three current locations separately, including the stale comment. At integration check review, the full drift set and the same lookups before responding. Check drift and lookup again after maintenance and at the tip. Include whether the rule shown still describes the known behavior, whether the earlier warning was outstanding, and whether a review could have prompted the next check. Use exact reasons and locations in the evidence. A co-located statement can help a reader who knows which line to check but can also give obsolete advice. Keep this example separate from the [broader move comparison](move-review.md), which tests confirmation of unchanged text under a different sampling rule.
