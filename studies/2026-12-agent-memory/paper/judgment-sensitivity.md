# How much can disagreements move the results?

This note follows the [seven reviews](inventory.md), [file comparison](file-control.md) and [direct edit check](lines-revisited.md). The outcomes were already known. Keep every original estimate and its own selection of readings. The calculations here describe only the observed disagreements of the same AI reader.

## What the second look found

Among the 145 direct overlaps, 134 readings agreed with the first on whether a decision was present, 127 agreed on whether to revise it and 113 matched exactly. Five pairs gained a decision and six lost one. Fifteen gained a revision and three lost one. Relative to the previous **last** reading the respective counts were three and seven, then sixteen and four. Substituting only these targeted readings into the inventory would yield 531 decisions on 301 assignments, including 89 revisions. The first reading yielded 532 on 302, including 77 revisions.

Of the 67 cases with multiple earlier readings that agreed exactly, 66 kept the same presence judgment and 62 the same revision judgment. Among the 65 cases read once before, those counts were 58 and 55. The [cross-tabulations](revisit-results.json) also include the 13 earlier disagreements. Showing the edited line can change what the assessor attends to. Direct overlap selects for relevance and revision, so a rate here should not be extrapolated to other cases.

## One pair can carry two instructions

Thirteen earlier judgments to preserve became judgments to revise. A change may establish a constraint and implement it with an assumption that will later fail. The evaluations permit only one judgment per pair.

* [dataclasses-jsonschema 110](https://github.com/s-knibbs/dataclasses-jsonschema/pull/110) made permissive enum decoding retain the original value. [Issue 134](https://github.com/s-knibbs/dataclasses-jsonschema/issues/134) reported a failure for optional enums. [Change 135](https://github.com/s-knibbs/dataclasses-jsonschema/pull/135) kept the permissive behavior but unwrapped optional types before testing enum membership. See direct edit 137. The check changed. The reason to keep the value survived.
* [Serverless 7044](https://github.com/serverless/serverless/pull/7044) set only the available environment values. [Issue 7343](https://github.com/serverless/serverless/issues/7343) extended local configuration to containers. [Change 7375](https://github.com/serverless/serverless/pull/7375) kept the presence guards but changed the source of the values. See direct edit 82.

These are retrospective examples. Some disagreements are mistakes, including the [missed grouping fix](inventory.md). A passage-level assessment would allow separate claims to have different lifetimes. Neither counting all disagreements as errors nor excusing them all as alternative interpretations would be justified.

## Hold the results of each search fixed

For each [issue-based comparison](file-control.md) keep exactly the same earlier releases, rankings and vacancies. Use the regional returns and the discussion-and-patch ranking of all eligible first-parent log hits. The first comparison assigns each job the same number of records as regional lookup. Two others allow each method at most one or three records per job independently. Repeat after removing the initial history hits. Consider a job covered if at least one selected record carries a decision. Repeat for a revision alone.

Allow each release and assignment pair to take any value actually given to that pair, including the direct edit check. When both methods return the same pair, both receive the same value. For each job start with neither method covered. For every pair update the set of feasible coverage states by keeping the old state if a negative was observed and adding coverage for every method containing that pair if a positive was observed. At most four states exist. Take the minimum and maximum difference in covered jobs for that assignment and sum the extrema. Pairs belong to only one assignment, so the endpoints are attainable if readings can be chosen separately across pairs. Different endpoints need not arise from one coherent reading of the whole history.

The [output](decision-stability.csv) gives regional minus ranked history. After initial search, at matched depth, 11 of the 781 distinct selected pairs had both positive and negative readings. The difference of three covered jobs ranges from −1 to +4 across recorded judgments. With independent caps of one and three the differences range from −11 to −10 and −21 to −17. The latter comparisons use unequal numbers of records. These are sensitivity ranges. They omit unobserved disagreements, systematic errors and sampling uncertainty. A stable sign alone says nothing about tasks solved.
