# m3m research

This repository holds some of the research behind [m3m](https://m3mlabs.com), a team memory for AI agents. Each study has its own folder under `studies/`, with its plans, code, results and limits.

| Study | Question | Read |
| --- | --- | --- |
| [Agent memory, December 2026](studies/2026-12-agent-memory/README.md) | What should an agent remember, and does a saved note help the next agent? | [Blog post](https://m3mlabs.com/blog/what-should-an-agent-remember) |
| [Checking notes, December 2026](studies/2026-12-checking-notes/README.md) | What does a second agent find when it checks notes that another agent wrote? | [Blog post](https://m3mlabs.com/blog/what-the-agent-didnt-read) |

m3m Labs makes m3m and runs these studies. AI agents ran and graded much of the work under our direction. Each study states what it cannot show.

## Licence

Code is under the [Apache License 2.0](LICENSE). Our data and writing are under [CC BY 4.0](LICENSE-CC-BY-4.0). Some results quote code, issues and comments from other public projects. That material stays under its own project's licence.

## Add a study

Create `studies/<year>-<month>-<topic>/`. Give it a README that starts with the question, the answer and the limits, and keep its code, data and dependencies inside that folder. A study should run without files from another study.
