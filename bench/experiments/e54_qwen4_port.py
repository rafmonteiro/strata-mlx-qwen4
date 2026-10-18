"""Qwen4-35B-A3B (unsloth UD-IQ3_XXS) on the 24 GiB M4 Pro: answers with and without the file's own draft head.

Two engines share one model in one process, experts read from the SSD under the memory rule; each prompt is
read anew (reset) and answered greedily to 200 tokens or the end of turn, in two rounds (the second with the
expert store warm). Usage: uv run python bench/experiments/e54_qwen4_port.py <first shard> <tokenizer dir>
"""

import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
import mlx.core as mx
from transformers import AutoTokenizer

from strata_mlx.engine import Engine
from strata_mlx.load import load
from strata_mlx.paged import machine_memory

PROMPTS = ["Write a Python function that checks if a number is prime, with a docstring and tests.",
           "Explique em português, em um parágrafo, o que é um modelo mixture-of-experts.",
           "List the planets of the solar system with one fact about each."]
LIMIT = 200


def main(shard: str, tokenizer: str):
    tok = AutoTokenizer.from_pretrained(tokenizer)
    t = time.perf_counter()
    model, _ = load(shard, expert_memory="auto")
    loaded = time.perf_counter() - t
    engines = {"plain": Engine(model, None), "head": Engine(model, model.file_mtp)}
    store = model.expert_store
    budget = store.fit(machine_memory()) if store is not None else None
    runs = []
    for rnd in range(2):
        for name, eng in engines.items():
            for q in PROMPTS:
                text = tok.apply_chat_template([{"role": "user", "content": q}], add_generation_prompt=True,
                                               enable_thinking=False, tokenize=False)
                ids = tok.encode(text, add_special_tokens=False)
                eng.reset()
                t0 = time.perf_counter()
                out = [eng.read(ids)]
                t1 = time.perf_counter()
                while len(out) < LIMIT and out[-1] != eng.eos:
                    out += eng.step(LIMIT - len(out), (eng.eos,))
                t2 = time.perf_counter()
                run = {"round": rnd, "engine": name, "prompt_tokens": len(ids), "first_token_s": round(t1 - t0, 3),
                       "tokens": len(out), "tok_s": round(len(out) / (t2 - t1), 2), "text": tok.decode(out)}
                runs.append(run)
                print(rnd, name, run["prompt_tokens"], run["first_token_s"], run["tokens"], run["tok_s"],
                      repr(run["text"][:60]), flush=True)
    result = {"shard": shard, "load_s": round(loaded, 1), "expert_budget_gb": budget and round(budget / 1e9, 2),
              "active_gb_after": round(mx.get_active_memory() / 1e9, 2), "runs": runs}
    out = ROOT / "bench/results/e54_qwen4_port.json"
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False))
    print("wrote", out)


if __name__ == "__main__":
    main(*sys.argv[1:3])
