"""Verify the restored persistent shards and the real serving path after the service is started."""

import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "bench"))
from drop_cache import in_memory
from tools.download_model import REVISION, SHARDS
from tools.serve_http import default_model_path


def post(path, payload):
    request = urllib.request.Request("http://127.0.0.1:8083" + path, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=900) as response:
        return json.load(response)


def main():
    model = default_model_path(Path.home())
    directory = Path.home() / "ai/models/Qwen3.8-Flash-Next-GSQ-RCO-GGUF"
    assert model.parent == directory / "Q2_0"
    manifest = json.loads((directory / "verified-shards.json").read_text())
    assert manifest["revision"] == REVISION
    for name, size, sha in SHARDS:
        path = model.parent / name
        assert path.is_file() and not path.is_symlink() and path.stat().st_size == size
        assert manifest["shards"][name]["sha256"] == sha
    config = json.loads((Path.home() / ".cache/strata-mlx/hermes/server.json").read_text())
    assert config["args"][config["args"].index("--native") + 1] == str(model)
    result = {"date": time.strftime("%Y-%m-%dT%H:%M:%S%z"), "manifest": manifest, "service_model": str(model),
              "change": subprocess.check_output(["jj", "log", "-r", "@", "--no-graph", "-T", "change_id.short(8)"],
                                                 cwd=ROOT, text=True).strip(),
              "purpose": "restore and connectivity check, not a performance comparison",
              "background_gpu_work": "Desktop applications left open; not measured."}
    result["load"] = post("/v1/load", {})
    result["after_drop_gb"] = {str(p): in_memory(str(p), drop=True) for p in model.parent.glob("*.gguf")}
    result["response"] = post("/v1/chat/completions", {
        "model": "qwen3.8-flash-next-q2_0", "messages": [{"role": "user", "content": "Reply exactly MODEL_RESTORED_OK"}],
        "temperature": 0, "max_tokens": 32, "chat_template_kwargs": {"enable_thinking": False},
    })
    assert result["response"]["choices"][0]["message"]["content"].strip() == "MODEL_RESTORED_OK"
    result["status"] = "ok"
    (ROOT / "bench/results/e53_persistent_model.json").write_text(json.dumps(result, indent=2) + "\n")
    print("Both persistent shards verified; real service replied MODEL_RESTORED_OK")


if __name__ == "__main__":
    main()
