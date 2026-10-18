"""Run the pinned Strata HTTP frontend against this repository's MLX engine for local clients."""

import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
MODEL_REVISION = "ed59f92082b1e93c0e96d60a8b11aab089b52f09"
HTTP_REVISION = "1cbcacbcae2953f3be9edc46369f0c875bc6ab8b"


def default_model_path(home):
    filename = "Qwen3.8-Flash-Next-GSQ-RCO-Q2_0-00001-of-00002.gguf"
    persistent = home / "ai/models/Qwen3.8-Flash-Next-GSQ-RCO-GGUF/Q2_0" / filename
    legacy = (home / ".cache/huggingface/hub/models--ISTA-DASLab--Qwen3.8-Flash-Next-GSQ-RCO-GGUF"
              / "snapshots" / MODEL_REVISION / "Q2_0" / filename)
    return next((path for path in (persistent, legacy) if path.is_file()), persistent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=8083)
    parser.add_argument("--context", type=int, default=65536)
    parser.add_argument("--idle-unload", type=int, default=600)
    parser.add_argument("--model", type=Path, help="first Q2_0 GGUF shard; default prefers ~/ai/models over the HF cache")
    args = parser.parse_args()
    cache = Path.home() / ".cache/strata-mlx"
    upstream = cache / "Strata-http"
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if revision != HTTP_REVISION:
        parser.error(f"HTTP frontend must be at {HTTP_REVISION}; got {revision}")
    model = args.model.expanduser().resolve() if args.model else default_model_path(Path.home())
    mtp = cache / "mtp"
    if not model.is_file() or not (mtp / "mtp-manifest.json").is_file():
        parser.error("run tools/download_model.py for both Q2_0 shards and download the draft head (README.md)")
    runtime = cache / "hermes"
    runtime.mkdir(parents=True, exist_ok=True)
    tokenizer = runtime / "tokenizer"
    if not (tokenizer / "chat_template.jinja").exists():
        subprocess.run([sys.executable, str(upstream / "tools/strata_tokenizer.py"), "--gguf", str(model),
                        "--out", str(runtime), "--check"], check=True)
    config = {
        "exe": str(ROOT / "strata-mlx"), "cwd": str(ROOT),
        "args": ["--native", str(model), "--mtp", str(mtp), "--spec", "4", "--max-context", str(args.context),
                 "--expert-memory", "available"],
        "tokenizer": str(tokenizer), "model_name": "qwen3.8-flash-next-q2_0",
        "host": "127.0.0.1", "lazy_load": True, "idle_unload_s": args.idle_unload,
        "fit_max_tokens": True, "engine_silence_s": 900, "open_browser": False,
        "log": str(runtime / "engine.log"),
    }
    config_path = runtime / "server.json"
    config_path.write_text(json.dumps(config, indent=2) + "\n")
    os.environ["MTL_DEBUG_LAYER"] = "0"
    os.execv(sys.executable, [sys.executable, str(upstream / "serve/server.py"), "--engine", "strata",
                            "--config", str(config_path), "--host", "127.0.0.1", "--port", str(args.port)])


if __name__ == "__main__":
    main()
