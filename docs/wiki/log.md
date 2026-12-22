# Log

> 中文摘要:知识库的变更记录,最新的在前。每行写日期、jj change ID、改了哪些页、依据什么。

- 2026-12-22 · [ymztpqtn] · Qwen4 served over HTTP: serve.py takes the file's draft head when --mtp is not
  given; serve_http.py reads the file for a head of its own, keeps a config and tokenizer per model, strips
  {% generation %} from the template, and defaults Qwen4 to --expert-memory auto (0.5 GB under `available`
  on a busy 24 GiB Mac: 7 tok/s; auto: 34-38). http-frontend.
- 2026-12-22 · [rxuvmkxp] · e54: Qwen4-35B-A3B (unsloth UD-IQ3_XXS) runs: loader splits the merged weights,
  takes the trunk as block_count less nextn, reads the n-gram constants from the file, unpacks Q8_0
  hyper-connections to float16, builds the draft head from blk.40; Q4_K expert kernel. 24 GiB M4 Pro: 16-22
  tok/s plain, 22-37 with the head, against 12-16 for llama.cpp 1.2.0. model-files, hyper-connections,
  guess-acceptance.
- 2026-10-17 · [pxknlpwk] · e53: model-files (new), http-frontend: a loaded engine held deleted HF-cache
  shards, so loaded health did not prove restart availability. Added pinned, hashed regular-file downloads
  under ~/ai/models and persistent-first serving paths with legacy fallback; no engine or model changes.
- 2026-10-17 · [qyrzvspp] · e52: Hermes uses the local draft-enabled model through pinned Strata HTTP,
  verified SSE and an actual terminal-tool round trip. http-frontend (new), available-memory. Hermes refuses
  32K declared context; both ends now use 65,536. Added loopback launchd service, private config backups,
  provider-preservation tests, and JSON Schema validation dependency; native engine unchanged.
- 2026-10-17 · [rtvzulmy] · e51: harder coding task on the actual 24 GiB M4 Pro with drafts: 871 input tokens,
  3,090 output, 13.19 tok/s, 17.25 s first token, 84.0% acceptance; unedited code passes 116/119 checks,
  failing cycle witnesses. guess-acceptance, draft-window, measurement-noise. Prompt, verifier, output and
  failures retained; shared harness extended for prompt files, larger budgets and generation progress.
- 2026-10-17 · [knlpplyo] · e50: draft-enabled request on the actual 24 GiB M4 Pro: same 110 output IDs,
  9.76 tok/s, 2.55 s first token, 55/164 guesses accepted, 6.9 GB expert cache. draft-window,
  guess-acceptance, expert-store, swapping. Separate launches do not isolate a speed effect; e49's harness
  extended with an optional draft head and acceptance counters, keeping its original no-head defaults.
- 2026-10-17 · [xwzwqzlo] · e49: actual 24 GiB M4 Pro, macOS 26.3.1, Q2_0 without draft head: 38.7 s startup,
  2.10 s first token, 110 tokens at 11.6 tok/s; system swap use grew 6.35 GiB. gpu-generation, expert-store,
  memory-rule, swapping. One cold-file-cache request with the desktop left open.
- 2026-10-16 · [szyzmoou] · e48: as a 48 GB machine wired, a full desktop open: the engine compressed, 10-15 tok/s;
  simulated-machine, swapping, system-reserve, expert-store.
- 2026-10-16 · [zzzlsupr] · e47: an unwired hold of 96 GiB kept 8.9 resident, so the hold is wired since; simulated-machine,
  swapping, measurement-noise.
- 2026-10-16 · [tukzwlpx] · A hold is judged by its resident part, not its footprint, which counts swapped pages too;
  the run counts this process's own memory compressed or swapped out (bench/memory.py:own). e46's "hold whole"
  corrected; simulated-machine, swapping.
- 2026-10-16 · [vrnvzqql] · e46: as a 48 GB machine with 80 GiB held; simulated-machine, swapping, system-reserve,
  measurement-noise.
- 2026-10-15 · [wumtsnom] · simulated-machine, working-memory: memory held by another process and the kernel's
  footprint (bench/memory.py, bench/paged.py --hold); a first run as a 96 GB machine; MLX's arrays miss 1.55 GB
  of what the process holds.
- 2026-10-15 · [owsylkrr] · No concept changed. Updating this knowledge base made a fixed step: AGENTS.md lists it,
  and the checker fails a change to strata_mlx/ or bench/ without a line here, and an experiment from e43 on
  without its page.
- 2026-10-15 · [oonxmoxu] · measurement-noise: a control engine, the same setting as the baseline, says what a
  one-process comparison cannot tell apart; from the M5 Ultra's run in pull request 9's thread.
- 2026-10-15 · [uvunqsoq] · hyper-connections, gpu-generation: the fusion limit chosen by GPU generation (8 from 17,
  6 below), from the M5 Ultra's measurement in pull request 9's thread.
- 2026-10-14 · [nlykrpkv] · Every concept given an area, and graph.md drawn as an overview of the areas and one diagram
  for each. Three areas added: "Reading prompts" (prompt-chunk, expert-tiles, kept-floats, gpu-idle; ngram-table
  moved here), "Conversations" (recurrent-state, attention-cache, checkpoints, conversation-parking,
  session-files, stopping), "Precision" (float32-path, tf32-on-m5, reference-agreement; exactness moved here),
  from ROADMAP.md's "Done" and prompt sections, e29 to e33, issues 1, 3 and 5, pull request 7.
- 2026-10-14 · [wvuromwk] · "Memory and smaller Macs": thirteen concepts (memory-rule, system-reserve, working-memory,
  available-memory, swapping, simulated-machine, expert-store, ssd-reads, page-cache, dense-blocks,
  layer-major-prefill, layer-read-ahead, router-lookahead) from ROADMAP.md's sections on small Macs, e35 to e40,
  issues 3, 4, 6 and 8 and pull request 7; ngram-table given its relation to the page cache.
- 2026-10-14 · [skkpzrnm] · started as a pilot: "Writing answers", eleven concepts, three
  experiments (e43-e45) drawn from ROADMAP.md, pull requests 9 and 10, and [skxmzozu] [wykuvxvr] [tmyqkuqv]
  [zryukqou]; the checker and the graph.
