---
id: e54
script: bench/experiments/e54_qwen4_port.py
change: rxuvmkxp
date: 2026-12-22
---
# e54: Qwen4-35B-A3B through the same engine

## Question

Qwen4-35B-A3B's GGUF files carry the same architecture name as Flash-Next (`qwen4exp`: hyper-connections, the
indexer's sparse attention, the n-gram table). Does the engine run one of them, and how does it compare with
llama.cpp on the same machine and file?

## Setup

- Actual M4 Pro, 24 GiB, macOS 26.3.1. Desktop applications open (Docker's VM 2.1 GB, ChatGPT, Hermes, VS Code);
  swap 18-19 of 20 GB in use before the run. GPU use by others not measured.
- File: unsloth `Qwen4-35B-A3B-GGUF`, `UD-IQ3_XXS`, two shards (17.2 + 11.5 GB). 40 trunk blocks and one draft
  block (`blk.40`, `nextn`); experts IQ3_XXS / IQ3_S / IQ4_XS, eight trunk tensors and the draft block's in Q4_K;
  dense layers Q8_0, Q6_K, Q4_K and BF16; the n-gram table IQ4_NL, 160,003,584 rows of 128.
- Change rxuvmkxp. The loader (`strata_mlx/load.py:load`) now: takes the trunk as `block_count` less
  `nextn_predict_layers`; splits the weights the converter writes as one (`attn_qkv_gate` = [qkv | gate],
  `ssm_beta_alpha` = [beta | alpha], `hc_*_down_inject` = [down | inject]) by rows; takes the n-gram hash
  constants from the file (Qwen4's vocabulary base is 10,000,000, not the port's 20,000,000); unpacks the
  hyper-connections to float16 (`strata_mlx/load.py:float_linear`), which the fused kernels read; and builds the
  draft head from the file's block (`strata_mlx/mtp.py:Mtp`), not from the checkpoint's files. `blocks.py`
  gains a Q4_K kernel for experts.
- Tokenizer: `Qwen/Qwen4-35B-A3B` `tokenizer-compat`. Chat template, thinking off. Greedy.
- Script: two engines over one model in one process, experts read from the SSD under the memory rule
  (`expert_memory="auto"`, budget 8.3 GB); three prompts each read anew, up to 200 tokens, two rounds.
- llama.cpp baseline, measured before in a separate process (not interleaved): Homebrew `llama-server` 1.2.0
  (build 13368), same file, `-ngl 99 -fa on -ctk q8_0 -ctv q8_0`, `--spec-type draft-mtp --spec-draft-n-max 2`.

## Result

The answers are right (the prime function with doctests, the paragraph in Portuguese, the planets).

| engine | first round tok/s | second round tok/s |
| :--- | :--- | :--- |
| strata-mlx, no draft head | 15.8 / 20.5 / 20.8 | 22.2 / 18.5 / 20.0 |
| strata-mlx, draft head | 37.2 / 21.6 / 26.1 | 30.6 / 22.9 / 23.5 |
| llama.cpp with its draft (separate run) | 16.1 (code) / 12.4 (Portuguese) | |

Prompts of 36-43 tokens: 1.2-3.0 s to the first token here; llama.cpp read prompts at 6-10 tok/s, with the
compressed-attention layers on the CPU ("Flash Attention over K/V rows not supported"). Load 7.4 s with the
files in the page cache (38 s cold); 13.0 GB active after the runs, against 17 GB wired by llama.cpp, which
pushed the rest of the machine into swap.

With the head, the answers differ from the plain engine's after a few dozen tokens (an en dash written as an em
dash; the Portuguese paragraph goes on longer): multi-token passes in float16, as with Flash-Next [[exactness]].

## Conclusion

The engine runs Qwen4-35B-A3B from an off-the-shelf GGUF with a handful of loader changes and one kernel. On this
machine it answers 1.3-2.3 times as fast as llama.cpp from the same file, in less memory. The draft head helps
code most (1.4-2.4 times the plain engine) and prose little.

## Concepts

[[model-files]], [[hyper-connections]], [[expert-store]], [[guess-acceptance]], [[exactness]]
