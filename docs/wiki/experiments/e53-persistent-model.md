---
id: e53
script: bench/experiments/e53_persistent_model.py
change: pxknlpwk
date: 2026-10-17
---
# e53: restore the model outside the Hugging Face cache

## Question

Can the deleted model be downloaded as persistent regular files and the HTTP service load those paths again?

## Setup

- Actual M4 Pro, 24 GiB, macOS 26.3.1, same Q2_0 and draft head as e52. Change pxknlpwk, parent qyrzvspp.
  Desktop applications remained open; GPU use was not measured. This is a storage and connectivity recovery,
  not a settings comparison or speed benchmark.
- The old `~/.cache/huggingface/hub` directory was missing. The HTTP server reported `loaded=true`, and its
  engine's `lsof +L1` entries showed both deleted shards still open. The cause of deletion is not known.
- Only 41 GiB was initially free. The first shard started downloading while Hermes was active. Unload
  returned HTTP 409 while requests were running; the service was paused only after an idle unload succeeded.
  No active request was forcibly killed. Free space did not immediately rise; local Time Machine snapshots
  were present. No backups were manually deleted. Foundation reported about 62.1 GB available for important
  usage versus 17.4 GB immediately free partway through the first shard.
  During downloading the snapshot list shrank from eleven entries to two and free space rose to 47 GiB;
  macOS reclaimed space without any manual snapshot deletion.
- `tools/download_model.py` downloads the same two pinned Q2_0 shards with Hugging Face `local_dir`, using
  resumable HTTP downloads. Destination: `~/ai/models/Qwen3.8-Flash-Next-GSQ-RCO-GGUF/Q2_0/`.
  Revision `ed59f92082b1e93c0e96d60a8b11aab089b52f09`; expected hashes are embedded in the downloader.
- Each finished file must be regular, the expected size and SHA-256. `verified-shards.json` stores the
  verification results outside the cache. `tools/serve_http.py` now prefers this directory, retains the old
  cache fallback, and accepts `--model` for an explicit first-shard path. Hermes's provider configuration and
  the draft-head directory are unchanged.

## Verification procedure

```sh
uv run python tools/download_model.py
launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/io.strata-mlx.hermes.plist
uv run python bench/experiments/e53_persistent_model.py
```

The smoke script checks both regular files against the downloader's pinned size/hash manifest, verifies
the server config points at the persistent first shard, loads the real model, drops both shards from the
page cache and asks for exactly `MODEL_RESTORED_OK`. It stores its response and manifest in
`bench/results/e53_persistent_model.json`. Hashing is performed by the downloader; the smoke script checks
that saved verification manifest and file sizes rather than hashing another 66 GB.

## Result

Both files downloaded and passed full SHA-256 verification as regular files:

| shard | bytes | SHA-256 |
| :--- | ---: | :--- |
| 1 of 2 | 37,623,740,192 | `69820c02ec7d0b45ef2ebb19d6620299db749fe2aded7f39f93c6b88b199b720` |
| 2 of 2 | 28,800,138,432 | `316b46f3a2dbd68c900f43136ab9449f9dcc3725dfd8c794847c204bc161e113` |

Total 66,423,878,624 bytes (66.4 GB). The launch agent was bootstrapped again, its generated `--native` path
points at the persistent folder, and a fresh model load plus a real request returned `MODEL_RESTORED_OK`.
The verification manifest and API response are preserved in `bench/results/e53_persistent_model.json`.
The draft head and Hermes provider selection remain unchanged. The service is running with idle unload
enabled, and the full repository suite passed 484 tests; wiki validation has zero errors or warnings.

## Conclusion

The old health response was insufficient evidence of durable model availability: open deleted files kept
the running process alive. Persistent file placement plus a successful fresh load is the recovery criterion.
The new regular-file download and fresh serving-path check both passed.
This work changes download and serving paths, not kernels, inference settings or model weights.

## Concepts

[[model-files]] [[http-frontend]]
