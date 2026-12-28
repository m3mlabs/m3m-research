# Two interruptions in the historical replay

The [route comparison](return-routes.md) uses one m3m version throughout. This log records changes made after the start of data collection. Model sessions are independent of this reconstruction.

## An explicit refusal

At [SwiftSyntax 6df9642](https://github.com/apple/swift-syntax/commit/6df964239288312a1ecf4e5b6fc0b48f942536af) a proposed three-part record included a large generated file. The CLI reported a total of 72,228 bytes against a limit of 65,536 and wrote nothing. The first driver recognized the singular form of selection errors and stopped on this plural form. We added an exact check for this batch limit and treated it under the existing one-retry rule. The repaired coordinates were identical here and were refused again. No smaller proposal was substituted. The store summary counts these occurrences separately.

## A guard on a process

The debug build timed out during range review of [Argo 09a3e1c](https://github.com/argoproj/argo/commit/09a3e1c1a519345a1bff88f84457431ec1b5270b). The process guard was 45 seconds. At that point we held complete records of 1,477 scheduled steps, including 142 steps in Argo. This is a count of distinct revisions scheduled for reading or writing. A step may have no usable checkout or selection, or include several operations.

We rebuilt the identical 0.1.2 source at `936837bca5d8fd777d70e27ebbf4fd8cfefc68ef` with Cargo’s locked offline release profile. We gave each m3m invocation up to 1,800 seconds and verified each just-written proposal with `show` by ID, checking the reason and expected revision token, in place of finding the proposal in a full store listing. Other proposals need not be listed to confirm the new one. The evidence uses the optimized replay from fresh stores throughout. The move study uses this same executable. The scope of the change excludes participant budgets and outcomes.

[The comparison](../review/citation_builds.py) checks the entire overlap of saved fields, including proposals, counts, pending sets and review flags. It omits process-specific data such as local identifiers, timings and paths to scratch directories. Each event is encoded as compact UTF-8 JSON with sorted keys, hashed with SHA-256 and paired with its revision. Sorting these pairs by revision and hashing their array the same way gives the reference fingerprint in [the build receipt](citation-builds.json). The offline check reconstructs it from the complete replay. An operator with the two local event directories can also supply `--private` and their parent directory to check the individual files. Matching this prefix does not certify later observations on a different build or provide a latency benchmark.
