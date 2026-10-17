---
id: e52
script: bench/experiments/e52_hermes_connection.py
change: qyrzvspp
date: 2026-10-17
---
# e52: Hermes connected through Strata's HTTP frontend

## Question

Can the installed Hermes agent use this MLX engine as its default local model, including streaming and an
actual tool call with its result sent back to the model?

## Setup

- Same actual Apple M4 Pro, 24 GiB, macOS 26.3.1, MLX 0.32.3, Q2_0 shards and verified MTP head as e51.
  Change qyrzvspp, parent rtvzulmy. Desktop applications remained open; GPU occupancy was not measured.
- Unmodified upstream Strata v0.1.40, commit `1cbcacbcae2953f3be9edc46369f0c875bc6ab8b`, checked out at
  `~/.cache/strata-mlx/Strata-http`. The frontend runs in this project's Python environment. Its tokenizer
  is extracted from the actual GGUF (248,320 entries, 247,587 merges); 16 round-trip strings pass.
- `tools/serve_http.py` writes runtime config outside the repository and runs the upstream server against
  this project's executable, draft head enabled, `--expert-memory available`, 65,536-token context.
- `tools/connect_hermes.py` installs `~/Library/LaunchAgents/io.strata-mlx.hermes.plist`, loopback-only port 8083,
  with lazy loading and idle unloading after 600 seconds. Hermes's default model becomes
  `qwen3.8-flash-next-q2_0`, named provider `strata-mlx`, OpenAI chat-completions mode, 65,536-token context,
  template thinking disabled. A non-secret `local` API-key placeholder satisfies the SDK; the loopback server
  does not require authentication. Other named/legacy providers and credentials remain intact.
- The pre-change config is backed up privately at
  `~/.hermes/config.yaml.pre-strata-mlx.20261017-191419-842113`; later reconfiguration backups are also retained.
  No user credentials or full Hermes configuration are checked into this repository.
- Smoke harness explicitly loads the model, evicts both GGUF shards before each client prompt, checks an
  HTTP SSE reply, then runs Hermes with its terminal toolset and rule injection disabled in an empty temporary
  workspace. It asks only for a harmless `printf` and its exact result. The model's copied expert cache remains
  warm. This checks routing and protocol behavior, not the performance of different settings.

## Result

- `/health` and `/v1/models` advertise the local Q2_0 model. The final smoke run's `/health` reports
  `max_context=65536`. SSE text returns exactly `STRATA_HTTP_OK`.
- The actual Hermes CLI selects the local model, emits a `terminal` tool call to print `STRATA_HERMES_OK`,
  receives a successful tool result, and returns exactly `STRATA_HERMES_OK` with exit status 0.
- Results, client chunks and Hermes events: `bench/results/e52_hermes_connection.json` and matching
  `.hermes.jsonl` / `.hermes.stderr.log`. The real server is managed by launchd, not by the experiment.
- The first attempt with a 32,768-token context failed in Hermes before sending an agent request: its
  installed minimum is 64,000. The evidence stays in `bench/results/e52_hermes_32k_attempt*`. The first successful
  64K attempt before installing schema validation stays in `bench/results/e52_hermes_before_schema*`.
- The first model load had 2.4 GB free plus 7.1 GB file cache and limited experts to 0.5 GB, versus the rule's
  6.9 GB. A subsequent load saw 8.2 GB free plus 5.2 GB file cache and selected 3.1 GB. These startup-dependent
  budgets show why this desktop's service uses `available`; no claim of zero swapping or optimal speed follows.
- An auxiliary structured-output request revealed that upstream's optional JSON Schema validator was absent.
  Added `jsonschema>=4.23,<5`, restarted the frontend, and reran the connectivity smoke. This validates returned
  schemas; it does not turn the engine into a grammar-constrained decoder.
- Reconfiguration tests check that provider credentials, other YAML sections and their comments survive;
  the original file is backed up and both resulting config and backup have mode 0600. An ambiguous nonempty
  provider-list format is rejected before modifying the file.
- Final validation: the wiki checker reports zero errors or warnings; the full repository suite passes
  483 tests. The running endpoint remains healthy with weights unloaded and automatic loading enabled.

## Conclusion

Hermes can use this draft-enabled MLX engine through the existing Strata HTTP layer, including a real tool
round trip. Its minimum declared context is a client constraint, not a failure of the 32K engine path. The
65,536-token service ceiling is not evidence that a full 64K Hermes conversation fits this busy 24 GiB machine
without memory pressure. Only a small terminal-tool interaction was exercised; the native engine is unchanged.

## Concepts

[[http-frontend]] [[available-memory]]
