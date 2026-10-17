---
id: e49
script: bench/experiments/e49_m4_pro_request.py
change: xwzwqzlo
date: 2026-10-17
---
# e49: a real request on a 24 GB M4 Pro

## Question

Does Q2_0 answer through the actual launcher on this 24 GB Mac, and how long does one short request take?

## Setup

- Apple M4 Pro, 24 GiB unified memory, macOS 26.3.1, MLX 0.32.3, change xwzwqzlo (parent szyzmoou).
- Q2_0, both GGUF shards, 66,423,878,624 bytes, Hugging Face revision
  `ed59f92082b1e93c0e96d60a8b11aab089b52f09` of ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF.
- Actual `strata-mlx --serve --native <shard 1> --spec 1`, no draft head; other defaults unchanged, including
  suffix lookup and automatic expert profiling. The log reports 6,158 experts preloaded, 8.5 GB of expert
  budget, 11.7 GiB of active weights. This is a post-warm-up request, not an empty expert store.
- Desktop applications stayed open. The raw result records the process inventory and CPU percentages;
  per-process GPU usage, power source, thermal state and energy use were not measured. This is not an isolated run.
- Both shards dropped from the page cache after READY, immediately before the request: 0 bytes resident in
  either file afterward. This leaves the engine's copied expert cache intact.
- Original Qwen tokenizer, every vocabulary entry checked against the GGUF's token ID. Chat template with
  thinking disabled, greedy sampling, no reused prompt, `ckpt=0`, maximum 128 new tokens.
- User prompt: "Explain how unified memory helps an Apple Silicon Mac run a language model. Use about
  100 words of plain English." Rendered prompt: 38 tokens.
- Script and raw results: `bench/experiments/e49_m4_pro_request.py`,
  `bench/results/e49_m4_pro_request.json`, `bench/results/e49_m4_pro_request.stderr.log`.

## Result

| metric | one request |
| :--- | ---: |
| Process launch to READY (load and warm-up) | 38.726 s |
| Request to first token (client wall clock) | 2.096 s |
| Server prompt processing | 2.0958 s, 18.13 tok/s |
| Generated tokens, including end marker | 110 |
| Server decode interval | 9.4717 s |
| Reported decode throughput (110 / interval) | 11.61 tok/s |
| Streamed tokens after the first / their interval | 11.51 tok/s |
| Request to DONE, excluding startup | 11.568 s |
| Output tokens / entire request time | 9.51 tok/s |

The answer was readable English about shared CPU/GPU RAM and ended at its own `<|im_end|>`, not the token limit.
The full text and timestamped protocol are in the JSON. Server decode throughput includes the first output
token, whose computation is charged to prompt processing; the streamed figure excludes it.

System swap in use rose from 155.62 MiB to 6,653.44 MiB (+6.35 GiB). This is a system-wide occupancy change,
not bytes swapped out or attribution to the engine. Child peak RSS was 10,726,178,816 bytes (9.99 GiB); RSS is
not total Metal allocation or the kernel's physical footprint. At the end, the shards had 0 and 0.068 GB of
file cache resident. No conclusion about long prompts, repeated requests, thermal stability, or draft-head
performance follows from this one request.

## Conclusion

- This actual 24 GB M4 Pro completes a short Q2_0 request through the launcher on macOS 26.3.1, including its
  kernels and warm-up. The project's macOS 27 test environment is not a hard blocker for this tested path.
- Without the draft head, the runtime fits an 8.5 GB expert budget; the static check's 6.1 GiB estimate
  reserves a draft head and other conservatively budgeted allocations. They are different configurations.
- 11.6 tok/s is one measured answer on a busy desktop with considerable swap growth, not an expected range
  for every M4 Pro or evidence that 24 GB runs without memory pressure.

## Concepts

[[gpu-generation]] [[expert-store]] [[memory-rule]] [[swapping]]
