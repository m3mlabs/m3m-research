# Correction before the scored restart

## Why the first screen was interrupted

The first version preserved the MLX-VLM cache across tool calls and processed prompts in chunks of 512 tokens. Several early sessions exhausted the tool budget. On inspection, the text embedding helper computes positions from the input it receives. Passing only the continuation could restart positions at zero. Explicit absolute positions alone left substantial disagreement on a long tool result. This warrants an inference check before interpreting the model's behavior.

Eight physical sessions and one reused result in `results/screen` were set aside together. No task, seed, prompt, assignment, reward or grading rule was selected or changed on the basis of performance. The original smoke request asked for a tool call with no other output. The corrected smoke request explicitly asks for the returned value too. It is separate from the evaluation prompts.

## Test and decision

I compared the first-token distribution returned by the generation loop with a direct forward pass of the same local quantized language model on the full text. Total variation is half the sum of absolute differences between the probabilities. The following diagnostic used the initial smoke conversation, then varied the returned file content. A difference in even the most likely token can occur with the incremental paths. These checks do not isolate a single cause or establish the accuracy of the model relative to another implementation.

| Tool content | Full, no chunks | Full, 512-token chunks | Reused prefix, 512-token chunks and absolute positions |
| --- | ---: | ---: | ---: |
| One-line file | 0.00000 | 0.16000 | 0.17422 |
| Rate-limit function | 0.00001 | 0.17779 | 0.18150 |
| m3m skill | 0.00002 | 0.13097 | 0.10447 |
| Repeating text | 0.00002 | 0.70462 | 0.72354 |

All scored sessions in `results/pilot` process a full, unchunked transcript at each turn. Normal token-by-token decoding within that turn still uses a cache. The smoke check now requires a correct read and answer plus less than 0.001 total variation against the direct path on three prompts. The corrected request produced distances of 0.000016, 0.000008 and 0.000010 for 692, 1,998 and 1,466 tokens respectively on this Mac. The checked checkpoint and runner are identified by the manifest.

## Consequences for cost and interpretation

The original 16,384-token context limit remains an outer bound. A new **6,144-token input ceiling per turn** limits peak allocations on the 48 GB machine. A longer prompt stops that session with `context_cap` and contributes no processed input for that turn. Keep any existing edit and count the stop. There is no truncation of the evidence. The full-prompt choice increases elapsed time and repeated input tokens. Do not price the results as if a server had reused the prompt. Test agreement on multi-turn inputs before enabling a faster path.

All weight files and the tokenizer were verified against the pinned manifest. The engine is MLX-VLM 0.8.5 on MLX 0.33.0. The experiment uses text only, the local compatibility template and the [four-bit MLX conversion](https://huggingface.co/mlx-community/Qwen4-35B-A3B-4bit/tree/8f55c0174eea7d6ee46ccaefdc1b59b219800209). The sampling parameters follow the [Qwen4 model card](https://huggingface.co/Qwen/Qwen4-35B-A3B) for thinking mode. A 3B active mixture of experts still needs access to a much larger set of weights. The runtime reported 32.16 GB active after loading and a recommended GPU working set of 40.20 GB. Memory here is reported in decimal GB.
