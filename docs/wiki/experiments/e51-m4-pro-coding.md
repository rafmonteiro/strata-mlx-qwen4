---
id: e51
script: bench/experiments/e51_m4_pro_coding.py
change: rtvzulmy
date: 2026-10-17
---
# e51: a longer coding task on the 24 GB M4 Pro

## Question

Can the draft-enabled model complete a larger algorithmic coding task, at what speed, and does its unedited
implementation satisfy independent correctness checks?

## Setup

- Actual Apple M4 Pro, 24 GiB unified memory, macOS 26.3.1, MLX 0.32.3. Change rtvzulmy, parent knlpplyo.
  Same Q2_0 GGUF revision and verified draft-head tensors as e50.
- Actual launcher, `--mtp ~/.cache/strata-mlx/mtp --spec 4`, float16, greedy, thinking disabled, default adaptive
  draft policy and guessed rows. 6.9 GB expert budget; 5,003 experts preloaded in 1.8 s, 11.6 GiB active weights.
  The expert-use profile from previous requests was available. Both GGUF shards evicted after READY directly
  before GEN; both had zero file-cache pages resident. The engine's copied expert cache remained warm.
- Desktop apps remained open. Raw JSON contains the process inventory and VM snapshots; actual per-process
  GPU use, thermal state, power source and energy consumption were not measured.
- A complete build-dependency planner, specified in `bench/tasks/e51_build_graph.md`: validate mapping inputs,
  deduplicate dependencies, deterministic heap-based topological ordering, earliest/latest times, slack,
  lexicographic source-to-sink critical path with zero-duration tasks, and deterministic iterative cycle
  witnesses. 871 rendered prompt tokens, maximum 6,144 output tokens, `ckpt=0`, no prefix reuse.
- Independent tests in `bench/tasks/e51_build_graph_tests.py` were written before launching generation.
  They use exhaustive permutations and path enumeration for 80 seeded six-node DAGs, handwritten edge cases,
  invalid inputs, generators, a 2,000-node chain, a 1,500-node cycle and a branching graph with exponentially
  many paths. The model was not given these test implementations.
- Entry point: `bench/experiments/e51_m4_pro_coding.py` (shared e49 harness with optional prompt file and larger
  output budget). Full timing and protocol: `bench/results/e51_m4_pro_coding.json`; engine log in the matching
  `.stderr.log`. Unedited code-fence extraction: `bench/results/e51_generated_build_graph.py`.

## Result

| metric | coding request |
| :--- | ---: |
| Launch to READY | 35.357 s |
| Prompt tokens | 871 |
| Prompt processing | 17.2495 s, 50.49 tok/s |
| Time to first token | 17.250 s |
| Output tokens (including code fences and end marker) | 3,090 |
| Server decode interval | 234.2543 s |
| Output / server decode interval | 13.19 tok/s |
| Streamed tokens after first / their interval | 13.19 tok/s |
| Request wall time, excluding startup | 251.504 s (4 min 12 s) |
| Output / entire request interval | 12.29 tok/s |
| Proposed / accepted draft tokens | 2,633 / 2,212 |
| Draft acceptance | 84.01% |
| Generated module | 365 lines |
| Independent checks | 116 passed, 3 failed (119 total) |

The model stopped on its own end marker rather than the output limit. It produced one complete Python module
without repairs or a second attempt. The server decode-rate convention includes the first token whose
computation belongs to prompt time; the separate streamed rate excludes it.

The verifier was run explicitly, separately from the repository suite:

```sh
uv run pytest -q bench/tasks/e51_build_graph_tests.py --junitxml=bench/results/e51_correctness.xml
```

Full failures are in `bench/results/e51_correctness.txt` and the JUnit XML. The failing tests cover an oriented
nontrivial cycle, deterministic cycle witnesses, and the deep cycle. `_find_cycle` returns tuples such as
`('a', 'a', 'c', 'b')`, which repeat the start at the beginning instead of closing the path. It also follows
incoming dependency links and would need to account for the required dependency-to-dependent orientation.
The self-cycle test passes. All 80 random DAG tests and the 2,000-node DAG chain pass.

Static inspection also finds repeated whole-graph successor searches in latest-time and sink calculations;
the tests passing do not prove the requested graph-processing efficiency or exhaust all possible inputs.
The generated implementation is preserved as evidence, not integrated into the engine.

System swap occupancy rose from 7,941.06 MiB to 8,187.19 MiB (+0.24 GiB), already high at the start.
Child peak RSS was 10,848,419,840 bytes (10.10 GiB), not total Metal allocation or physical footprint.
After the request the GGUF shards had 0 and 0.859 GB of file cache resident. Desktop load and memory pressure
were uncontrolled, so the rate is this request's observed throughput, not an isolated comparison with prose.

## Conclusion

The actual 24 GiB Mac completed a 3,090-token coding answer with the draft head, at 13.19 tok/s and 84.0%
acceptance. High draft acceptance means agreement with the trunk, not task correctness: the unedited module
still fails three cycle-witness checks. This is a single-shot test of this task, not a coding-quality score
for the model or a causal performance comparison with e50.

## Concepts

[[guess-acceptance]] [[draft-window]] [[measurement-noise]]
