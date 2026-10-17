---
id: e50
script: bench/experiments/e50_m4_pro_draft_request.py
change: knlpplyo
date: 2026-10-17
---
# e50: a draft-enabled request on a 24 GB M4 Pro

## Question

Does the same short request as e49 work with the model's own draft head, and what numbers does it report?
This is a functionality and request-timing measurement, not a controlled comparison of settings.

## Setup

- Same actual Apple M4 Pro, 24 GiB, macOS 26.3.1, MLX 0.32.3 and Q2_0 GGUF revision as e49.
  Change knlpplyo, parent xwzwqzlo. Desktop applications remained open; per-process GPU use and thermal
  state were not measured. A process inventory and system VM counts are in the raw JSON.
- Downloaded 31 BF16 draft-head tensors (5,214,301,696 bytes) using `tools/mtp_fetch.py`, pinned original
  checkpoint revision `de4b8e4d43b917e7706784d8bb445c9af86a3540`; fetch SHA-256 checks and offline verify passed.
  `load_mtp` quantizes the head's experts to four bits as usual.
- Actual launcher, `--mtp ~/.cache/strata-mlx/mtp --spec 4`. The runtime advertises `drafts=7`, adaptive windows,
  guessed output rows on and suffix lookup off (defaults with the head). Startup log: 5,003 experts preloaded,
  6.9 GB expert budget, 11.6 GiB active weights. e49 had 8.5 GB of experts and no head.
- Same e49 harness, 38-token rendered prompt, greedy, thinking disabled, `ckpt=0`, limit 128 output tokens.
  Both GGUF shards evicted after READY immediately before GEN; each had zero bytes of file cache resident.
  The engine's copied, preloaded expert cache was retained. The prior run's expert-use profile was available;
  this is not a pristine first-ever launch.
- Saved script `bench/experiments/e50_m4_pro_draft_request.py` uses the shared e49 harness; results and stderr
  are `bench/results/e50_m4_pro_draft_request.json` and `bench/results/e50_m4_pro_draft_request.stderr.log`.

## Result

| metric | draft-enabled request |
| :--- | ---: |
| Launch to READY (load and warm-up) | 34.645 s |
| Time to first token | 2.554 s |
| Prompt processing | 2.5535 s, 14.88 tok/s |
| Output tokens including end marker | 110 |
| Server decode interval | 11.2663 s |
| Output tokens / server decode interval | 9.76 tok/s |
| Streamed tokens after first / their interval | 9.67 tok/s |
| Request wall time, excluding startup | 13.820 s |
| Output tokens / entire request time | 7.96 tok/s |
| Draft tokens proposed / accepted | 164 / 55 |
| Accepted / proposed | 33.54% |

All 110 output IDs exactly match e49, including the model's own end marker. The full response is in the JSON.
As in e49, the server decode rate counts the first token, computed during prompt processing; the streamed
rate excludes it.

System swap in use: 6,645.44 to 8,005.06 MiB (+1.33 GiB), already much higher at the start than e49's 155.62 MiB.
This is system-wide occupancy, not engine-specific swap traffic. Child peak RSS 10,849,386,496 bytes (10.10 GiB)
does not account for total Metal allocation or physical footprint. At the end, the files had 0 and 0.116 GB
resident in the page cache.

## Conclusion

The actual draft-enabled launcher path works on this 24 GiB M4 Pro and macOS 26.3.1. It completed one short
answer at 9.76 tok/s with 33.5% draft acceptance and the same greedy token IDs as e49. The observed rate is
lower than e49's 11.61 tok/s, but these are separate launches with different expert budgets, expert profiles
and system memory state; they do not establish a causal slowdown or a general speedup claim. Such a claim
needs engines sharing weights in one process, shuffled passes and a baseline control, as the repository's
measurement rules require. Neither run measures long prompts or sustained usage.

## Concepts

[[draft-window]] [[guess-acceptance]] [[expert-store]] [[swapping]]
