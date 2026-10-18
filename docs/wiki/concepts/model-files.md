---
id: model-files
kind: component
area: memory
status: current
---
# Model files on disk

## What it is

The GGUF shards the engine must be able to open at startup, including the experts streamed from disk and the
n-gram table. A live process holding file descriptors is different from the paths still existing on disk.

## In this engine

`tools/download_model.py:main` downloads pinned Q2_0 shards into `~/ai/models/`, checks their sizes and SHA-256
hashes, and writes a verification manifest. `tools/serve_http.py:default_model_path` prefers that directory,
with the original Hugging Face cache location as a compatibility fallback. `--model` selects another path.

## Relations

The HTTP frontend depends on these paths at model load time (incoming relation from [[http-frontend]]).

## What we know

- The Hugging Face `hub` directory was absent while the server still reported `loaded=true`. `lsof +L1`
  showed the running engine retaining the two unlinked 37,623,740,192-byte and 28,800,138,432-byte shard files.
  Health therefore did not establish that a subsequent restart or idle reload could open the model [e53].
- The persistent download uses Hugging Face's `local_dir`, with real GGUF files outside `.cache`, not links
  into the disposable hub blob store. Both shards are checked against the pinned revision's hashes [e53].
- Removing the legacy cached path does not change model selection when the persistent copy exists; a
  regression test exercises persistent preference, legacy fallback and removal of the old path [e53].
- Qwen4-35B-A3B's GGUF (unsloth UD-IQ3_XXS) loads: same `qwen4exp` architecture, 40 trunk blocks plus the
  draft head as `blk.40` (`nextn`), three pairs of weights written as one, and hash constants of its own. The
  loader reads all of these from the file [e54].

## Open questions

- Placement outside a cache does not replace backups or prevent deliberate deletion. A loaded health check
  should be accompanied by path checks before promising that a service can restart.
