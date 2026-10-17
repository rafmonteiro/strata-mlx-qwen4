"""Connectivity smoke: real HTTP streaming, then a real Hermes terminal tool round trip."""

import json
from pathlib import Path
import subprocess
import sys
import time
import traceback
import urllib.request

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bench"))
from drop_cache import in_memory

BASE = "http://127.0.0.1:8083"
MODEL = "qwen3.8-flash-next-q2_0"
OUT = ROOT / "bench/results/e52_hermes_connection.json"


def request(path, payload=None):
    data = None if payload is None else json.dumps(payload).encode()
    return urllib.request.urlopen(urllib.request.Request(BASE + path, data=data,
                                  headers={"Content-Type": "application/json"}), timeout=900)


def drop_files():
    config = json.loads((Path.home() / ".cache/strata-mlx/hermes/server.json").read_text())
    args = config["args"]
    first = Path(args[args.index("--native") + 1])
    return {str(p): in_memory(str(p), drop=True) for p in first.parent.glob("*.gguf")}


def verify_schema():
    drop_files()
    with request("/v1/chat/completions", {
        "model": MODEL, "messages": [{"role": "user", "content": 'Return exactly this JSON object: {"ok":true}'}],
        "max_tokens": 64, "temperature": 0, "chat_template_kwargs": {"enable_thinking": False},
        "response_format": {"type": "json_schema", "json_schema": {
            "name": "hermes_connection", "strict": True,
            "schema": {"type": "object", "properties": {"ok": {"type": "boolean", "const": True}},
                       "required": ["ok"], "additionalProperties": False},
        }},
    }) as response:
        reply = json.load(response)
    assert json.loads(reply["choices"][0]["message"]["content"]) == {"ok": True}, reply
    return reply


def main():
    result = {"purpose": "connectivity and tools, not a performance comparison", "status": "starting",
              "provider": "strata-mlx", "base_url": BASE + "/v1", "model": MODEL,
              "date": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
              "chip": subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"], text=True).strip(),
              "macos": subprocess.check_output(["sw_vers", "-productVersion"], text=True).strip(),
              "change": subprocess.check_output(["jj", "log", "-r", "@", "--no-graph", "-T", "change_id.short(8)"],
                                                 cwd=ROOT, text=True).strip(),
              "background_gpu_work": "Desktop applications left open; not measured."}

    def save():
        OUT.write_text(json.dumps(result, indent=2) + "\n")

    save()
    try:
        with request("/health") as response:
            result["initial_health"] = json.load(response)
        with request("/v1/load", {"model": MODEL}) as response:
            result["load"] = json.load(response)
        print("Model loaded through HTTP", flush=True)
        result["http_files_after_drop_gb"] = drop_files()
        chunks = []
        with request("/v1/chat/completions", {
            "model": MODEL, "messages": [{"role": "user", "content": "Reply with exactly STRATA_HTTP_OK"}],
            "max_tokens": 64, "temperature": 0, "stream": True,
            "chat_template_kwargs": {"enable_thinking": False},
        }) as response:
            for raw in response:
                line = raw.decode().strip()
                if line == "data: [DONE]":
                    break
                if line.startswith("data: "):
                    chunks.append(json.loads(line[6:]))
        result["http_stream_chunks"] = chunks
        text = "".join(c.get("delta", {}).get("content", "") or ""
                       for chunk in chunks for c in chunk.get("choices", []))
        result["http_text"] = text
        assert text.strip() == "STRATA_HTTP_OK", text
        print("HTTP SSE passed:", text, flush=True)
        result["json_schema_response"] = verify_schema()
        result["hermes_files_after_drop_gb"] = drop_files()
        workspace = Path.home() / ".cache/strata-mlx/hermes/smoke-workspace"
        workspace.mkdir(exist_ok=True)
        argv = ["hermes", "chat", "--oneshot", "--format", "stream-json", "--ignore-rules",
                "--toolsets", "terminal", "--reasoning", "none", "--max-turns", "3", "--run-budget", "600",
                "--in", str(workspace), "--query",
                "Use the terminal tool to run exactly: printf 'STRATA_HERMES_OK\\n' . "
                "Then reply exactly STRATA_HERMES_OK. Do not use any other tools."]
        result["hermes_argv"] = argv
        result["status"] = "running_hermes"
        save()
        stdout_path = OUT.with_suffix(".hermes.jsonl")
        stderr_path = OUT.with_suffix(".hermes.stderr.log")
        with stdout_path.open("w") as stdout, stderr_path.open("w") as stderr:
            run = subprocess.run(argv, cwd=workspace, stdout=stdout, stderr=stderr, timeout=900)
        events = [json.loads(line) for line in stdout_path.read_text().splitlines() if line.startswith("{")]
        result["hermes_exit_code"] = run.returncode
        result["hermes_events"] = events
        terminal = [e for e in events if e.get("type") == "tool_result" and e.get("name") == "terminal"]
        final = [e for e in events if e.get("type") == "result"]
        assert run.returncode == 0, stderr_path.read_text()[-3000:]
        assert terminal and any("STRATA_HERMES_OK" in e["output"] and not e["is_error"] for e in terminal), events
        assert final and final[-1]["exit_code"] == 0 and final[-1]["text"].strip() == "STRATA_HERMES_OK", final
        result["status"] = "ok"
        print("Hermes terminal tool round trip passed", flush=True)
    except Exception:
        result.update(status="error", error=traceback.format_exc())
        raise
    finally:
        save()


if __name__ == "__main__":
    main()
