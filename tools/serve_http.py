"""Run the pinned Strata HTTP frontend against this repository's MLX engine for local clients."""

import argparse
import json
import os
import re
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from strata_mlx.gguf import GGUF  # noqa: E402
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
    parser.add_argument("--model-name", help="the name clients ask for; default from the file")
    parser.add_argument("--expert-memory", help="GB, auto or available; default available for Flash-Next (what is "
                        "free at the start, e52), auto for Qwen4, whose experts the rule fits beside desktop use (e54)")
    args = parser.parse_args()
    cache = Path.home() / ".cache/strata-mlx"
    upstream = cache / "Strata-http"
    revision = subprocess.check_output(["git", "-C", str(upstream), "rev-parse", "HEAD"], text=True).strip()
    if revision != HTTP_REVISION:
        parser.error(f"HTTP frontend must be at {HTTP_REVISION}; got {revision}")
    model = args.model.expanduser().resolve() if args.model else default_model_path(Path.home())
    if not model.is_file():
        parser.error(f"{model} is missing: run tools/download_model.py (README.md)")
    # Qwen4's files carry their draft head as a block of their own; Flash-Next's come with the head's folder
    meta = GGUF(str(model)).meta
    own_head = meta.get("qwen4exp.nextn_predict_layers", 0) > 0
    mtp = cache / "mtp"
    if not own_head and not (mtp / "mtp-manifest.json").is_file():
        parser.error("download the draft head (README.md)")
    name = args.model_name or ("qwen4-35b-a3b" if own_head else "qwen3.8-flash-next-q2_0")
    # each model its own tokenizer and config; the Flash-Next service keeps the folder it always had
    runtime = cache / ("hermes" if not own_head else f"hermes-{name}")
    runtime.mkdir(parents=True, exist_ok=True)
    tokenizer = runtime / "tokenizer"
    if not (tokenizer / "chat_template.jinja").exists():
        subprocess.run([sys.executable, str(upstream / "tools/strata_tokenizer.py"), "--gguf", str(model),
                        "--out", str(runtime), "--check"], check=True)
    # Qwen4's template marks the assistant's turn with `{% generation %}`, a tag of Hugging Face's that the
    # frontend's Jinja does not know and that changes nothing written
    template = tokenizer / "chat_template.jinja"
    text = template.read_text()
    plain = re.sub(r"{%-?\s*(end)?generation\s*-?%}", "", text)
    if plain != text:
        template.write_text(plain)
    config = {
        "exe": str(ROOT / "strata-mlx"), "cwd": str(ROOT),
        "args": ["--native", str(model)] + ([] if own_head else ["--mtp", str(mtp)])
                + ["--spec", "4", "--max-context", str(args.context), "--expert-memory", args.expert_memory or ("auto" if own_head else "available")],
        "tokenizer": str(tokenizer), "model_name": name,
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
