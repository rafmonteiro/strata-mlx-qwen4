---
id: http-frontend
kind: component
area: conversations
status: current
---
# The HTTP frontend

## What it is

The boundary between a chat client and the engine's token-ID line protocol. The frontend renders the model's
chat template, tokenizes messages and tool definitions, and converts generated tool markup to API tool calls.

## In this engine

`tools/serve_http.py:main` runs the unmodified Strata v0.1.40 HTTP server from its pinned checkout against
`strata_mlx/serve.py:main`. `tools/connect_hermes.py:configure` selects this endpoint in Hermes and preserves
other providers; `tools/connect_hermes.py:install_service` installs the per-user macOS launch agent.

## Relations

- depends-on → [[model-files]]: startup and reload require named GGUF files; a loaded health response remained true while the old files were unlinked, so the service now prefers verified regular files in ~/ai/models [e53]
- depends-on → [[available-memory]]: the local service caps experts against the memory available at startup; on the tested desktop the budget was 0.5 GB, then 3.1 GB after restarting, against the rule's 6.9 GB [e52]

## What we know

- A loaded status is not a model-path existence check: after the HF hub directory disappeared, the live
  engine still held both deleted shard files. The serving helper now prefers the persistent download folder
  and retains the old path only as a compatibility fallback [e53].

- Hermes's installed version refuses a declared context below 64,000 tokens, including an otherwise working
  32,768-token endpoint. The service and provider both declare 65,536; a real Hermes terminal-tool round trip
  then succeeds against Q2_0 with the draft head on this 24 GiB M4 Pro [e52].
- OpenAI streaming text and tool-call/result replay work through Strata's existing parser; a tokenizer
  extracted directly from this GGUF passes its 16-string round-trip check [e52].
- The service binds only 127.0.0.1:8083, starts with its model unloaded, and unloads weights after 600 idle
  seconds. The provider's template kwargs disable thinking. The model loads again on the next request [e52].
- JSON Schema validation requires the Python `jsonschema` package in the frontend's interpreter. It is now a
  project dependency; merely parsing an object is weaker than checking its schema [e52].
- Qwen4-35B-A3B through the same frontend (`tools/serve_http.py:main` with `--model`): the tokenizer comes from
  the GGUF with Strata's extractor, the template's `{% generation %}` tags removed (the frontend's Jinja does not
  know them), the draft head from the file. With `--expert-memory available` the 24 GiB M4 Pro, 0.5 GB free at
  the start, gave the experts 0.5 GB and answered at 7.1-7.8 tok/s; with `auto` (the rule, 8.3 GB) 34.3-38.1
  tok/s on a 300-token coding answer, 79-82% of guesses kept, a repeated prompt's first token in 78-101 ms [ymztpqtn].

## Open questions

- A successful short tool round trip does not establish long autonomous-session reliability, full-context
  memory use, every tool schema or vision support. This engine's endpoint is text-only.
