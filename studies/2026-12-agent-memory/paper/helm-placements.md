# Exact Helm placements

This precision note precedes running the [store replay](helm-review.md). At b12139a6e the validation edit covers lines 191–194. The controlling call and comment occupy lines 52–54. As in the other replays, if the client rejects a selection, try the nearest enclosing unique lines once and report both attempts.

That commit empties `cmd/helm/testdata/output/lint-quiet-with-warning.txt`. There is no surviving line to select. Record the failed screen. Add the same change’s `lint-quiet-with-error.txt` as a **substitute** test of a fixture location. Its fourth line changes from an absent-directory warning to a load error. Both files move in 726b2f6f0. Both change again in 08909e030. We know this from the Git diffs.

Use this same explanation at each admitted site.

> A chart can contain just CRDs or dependencies. Treat an absent templates directory as valid. A warning alone breaks helm lint --strict in CI. A regular file there still warrants a diagnostic. See Helm #8033 and #11586.

Visit each first-parent revision after the initial write that touched either file before the branch. Then visit the base, all six branch commits including the two merges, the mainline parent and the landing. Compare each range with its own first parent. During the branch also compare with the mainline parent using the merge base. Project only the production file and the two named text fixtures. Repeat with fresh stores. A review and a lookup are different requests. Preserve proposals separately from warnings.
