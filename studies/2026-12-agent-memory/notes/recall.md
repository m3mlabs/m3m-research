# What reaches a reader before a model gets involved?

**Search can return a fact, an m3m reason, both, or neither.** A second check found that a corrected reason can still be stale on one running client. These checks exercised real m3m binaries with synthetic tool events. No model or hosted workspace was involved.

## Same query, four outcomes

In a disposable repository, a support file explains that clients match a particular error message exactly before retrying. A proposed memory on the implementation carries the same constraint in different words. The implementation contains no mention of retrying.

I ran these shell commands and passed their outputs to the m3m post-tool hook in fresh sessions. Each row behaved the same under the Claude Code and Codex event formats.

| Shell command | Fact in ordinary output | Full reason from hook |
| --- | --- | --- |
| `rg -n retry .` | Yes | No |
| `rg -n retry support.txt api/limits.py` | Yes | Yes |
| `rg -n retry api/limits.py \|\| true` | No | Yes |
| `rg -n retry api \|\| true` | No | No |

Here the shell hook could identify the explicitly named implementation file. A matching line from a directory search alone did not trigger the same result. The two misses returned empty output and the shell finished successfully. A harness may handle a raw exit code of one differently. The probe always sends the post-tool event, even for the separately recorded exit-one case.

A simulated Claude Code `Grep` event naming the file produced no reason. A `Read` did. A partial read of an unrelated line produced a lookup hint. An explicit `m3m lookup` returned the full reason without any earlier search and after a failed search. In the same session a second identical full read was silent.

The [44 results](../results/recall.csv) from the [probe](../probes/recall.py) agreed on the pilot engine at `f169a922` and the engine built from `v0.1.2` at `936837bc`, with ripgrep 16.0.0. The direct CLI checks repeat under both labels. These are interface checks. A live agent could choose different commands, receive a truncated result or never make another model call.

## A corrected memory can arrive late

I used the installed 0.1.2 client, a real 0.1.2 server listening only on loopback and five separate Git clones, home directories, replicas and test credentials. The writer recorded a 250-row limit and later corrected it to 1,000 after a simulated vendor upgrade. The linked code stayed unchanged. Three independent runs gave the [same observations](../results/service.json).

| Client | Observation |
| --- | --- |
| Reader already running before the write | Its first read missed the record. A new session on that client saw 250. A fresh session after correction saw 1,000. |
| Reader that started before correction but had yet to open the file | Its first read after correction showed 250. Explicit lookup showed 1,000. Its next read also showed 1,000. |
| Same repository in a second workspace | Neither version appeared through file lookup. |
| Same workspace but a local-path origin | Neither version appeared through file lookup. Local-path clones have separate repository identities. |

The writer, both readers and the other-workspace control shared one synthetic remote URL. Git could use only local file transport. The probe used real writes and synthetic Codex session-start and file-read events. It checked file-specific lookup on the controls. It did not test access control between repositories in one workspace.

**Preserve the observation order.** A diagnostic lookup can refresh the reader’s replica and erase the behavior we want to measure. Inspect the authoritative state from another client. Record session start, last sync, hook output, explicit lookups and first model exposure separately. A silent repeat can mean the reader already saw the reason.

## Reproduce locally

The [service probe](../probes/service.py) takes a local server executable. Both scripts use temporary repositories and discard their test stores. Run from this experiment checkout with the installed CLI on the path, the pinned local engine at `./m3m` and the tagged source available in the sibling repository.

```sh
python3.12 probes/recall.py --m3m ./m3m
work=$(mktemp -d)
git -C ../m3m archive v0.1.2 | tar -x -C "$work"
cargo build --locked --offline --manifest-path "$work/Cargo.toml" --workspace --bins
python3.12 probes/recall.py --m3m "$work/target/debug/m3m"
python3.12 probes/service.py --server "$work/target/debug/m3m-server"
```

The offline build uses previously cached Rust dependencies. The release client needs a service. The standalone recall probe uses an engine-enabled build instead. The server starts on a free local port and stops at the end of the test.
