"""One real, cold-file-cache request through the launcher; not a controlled settings comparison."""

import argparse
import json
import os
from pathlib import Path
import queue
import resource
import subprocess
import sys
import threading
import time
import traceback

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "bench"))
from drop_cache import in_memory
from strata_mlx.gguf import GGUF, shards


def command(*args):
    return subprocess.check_output(args, text=True).strip()


def main(default_output="bench/results/e49_m4_pro_request.json", require_mtp=False,
         default_prompt_file=None, default_tokens=128):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", required=True)
    parser.add_argument("--tokens", type=int, default=default_tokens)
    parser.add_argument("--prompt-file", default=default_prompt_file)
    parser.add_argument("--request-timeout", type=float, default=1800)
    parser.add_argument("--mtp", required=require_mtp, help="downloaded draft-head folder; enables speculation")
    parser.add_argument("--output", default=default_output)
    args = parser.parse_args()
    output = ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    log_path = output.with_suffix(".stderr.log")
    result = {
        "date": command("date", "+%Y-%m-%dT%H:%M:%S%z"),
        "change": command("jj", "log", "-r", "@", "--no-graph", "-T", "change_id.short()"),
        "chip": command("sysctl", "-n", "machdep.cpu.brand_string"),
        "memory_bytes": int(command("sysctl", "-n", "hw.memsize")),
        "macos": command("sw_vers", "-productVersion"),
        "model": args.model,
        "draft_head": bool(args.mtp),
        "mtp_path": args.mtp,
        "max_new_tokens": args.tokens,
        "background_processes": command("ps", "-Ao", "pid,comm,%cpu"),
        "background_gpu_work": "Desktop applications left open; per-process GPU usage not measured.",
        "swap_before": command("sysctl", "vm.swapusage"),
        "vm_before": command("vm_stat"),
        "protocol": [],
        "status": "preparing",
    }

    def save():
        output.write_text(json.dumps(result, indent=2) + "\n")

    save()
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained("Qwen/Qwen3.8-Flash-Next")
    gguf = GGUF(args.model)
    vocabulary = gguf.meta["tokenizer.ggml.tokens"]
    assert all(vocabulary[i] == token for token, i in tokenizer.get_vocab().items()), "tokenizer IDs differ"
    result["tokenizer_ids_verified_against_gguf"] = True
    prompt = (Path(args.prompt_file).read_text() if args.prompt_file else
              "Explain how unified memory helps an Apple Silicon Mac run a language model. Use about 100 words of plain English.")
    rendered = tokenizer.apply_chat_template(
        [{"role": "user", "content": prompt}], tokenize=False, add_generation_prompt=True, enable_thinking=False)
    ids = tokenizer.encode(rendered, add_special_tokens=False)
    result.update(prompt=prompt, rendered_prompt=rendered, prompt_ids=ids, prompt_tokens=len(ids))
    paths = [f.path for f in shards(args.model)]
    del gguf
    argv = [str(ROOT / "strata-mlx"), "--serve", "--native", args.model, "--spec", "4" if args.mtp else "1"]
    if args.mtp:
        argv.extend(["--mtp", args.mtp])
    result["argv"] = argv
    lines = queue.Queue()
    process = None
    try:
        with log_path.open("w") as log:
            started = time.perf_counter()
            process = subprocess.Popen(argv, cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                       stderr=log, text=True, bufsize=1,
                                       env={**os.environ, "MTL_DEBUG_LAYER": "0"})

            def reader():
                for line in process.stdout:
                    lines.put((time.perf_counter(), line.strip()))
                lines.put((time.perf_counter(), None))

            threading.Thread(target=reader, daemon=True).start()

            def next_line(timeout):
                at, line = lines.get(timeout=timeout)
                if line is None:
                    raise RuntimeError(f"engine exited: {process.poll()}; see {log_path}")
                result["protocol"].append({"since_launch_s": at - started, "line": line})
                return at, line

            result["status"] = "starting"
            save()
            deadline = started + 1200
            while True:
                at, line = next_line(max(0.1, deadline - time.perf_counter()))
                print(line, flush=True)
                if line.startswith("READY"):
                    result["launch_to_ready_s"] = at - started
                    break
            result["file_cache_gb_before_request"] = {
                path: {"before_drop": in_memory(path), "after_drop": in_memory(path, drop=True)}
                for path in paths
            }
            sent = time.perf_counter()
            process.stdin.write(f"GEN {args.tokens} temperature=0 ckpt=0 " + ",".join(map(str, ids)) + "\n")
            process.stdin.flush()
            result["status"] = "generating"
            save()
            generated, times = [], []
            deadline = sent + args.request_timeout
            while True:
                at, line = next_line(max(0.1, deadline - time.perf_counter()))
                if line.startswith("T "):
                    generated.append(int(line.split()[1]))
                    times.append(at)
                    if len(times) == 1:
                        print(f"first token in {at - sent:.3f}s", flush=True)
                    elif len(times) % 256 == 0:
                        print(f"{len(times)} output tokens in {at - sent:.1f}s", flush=True)
                        result.update(partial_generated_tokens=len(generated),
                                      partial_response=tokenizer.decode(generated, skip_special_tokens=False))
                        save()
                else:
                    print(line, flush=True)
                if line.startswith("ERR"):
                    raise RuntimeError(line)
                if line.startswith("DONE"):
                    fields = line.split()
                    prompt_s, decode_s = float(fields[3]) / 1000, float(fields[4]) / 1000
                    result.update(
                        generated_tokens=len(generated), generated_ids=generated,
                        response=tokenizer.decode(generated, skip_special_tokens=False),
                        finish_reason=fields[5], reused_tokens=int(fields[8]),
                        accepted_draft_tokens=int(fields[6]), proposed_draft_tokens=int(fields[7]),
                        request_wall_s=at - sent, time_to_first_token_s=times[0] - sent,
                        server_prompt_s=prompt_s, server_decode_s=decode_s,
                        prompt_tokens_per_s=len(ids) / prompt_s,
                        decode_tokens_per_s=len(generated) / decode_s,
                        streamed_tokens_after_first_per_s=(len(times) - 1) / (times[-1] - times[0]) if len(times) > 1 else None,
                        end_to_end_tokens_per_s=len(generated) / (at - sent), status="ok")
                    break
            result["file_cache_gb_after_request"] = {path: in_memory(path) for path in paths}
            process.stdin.write("QUIT\n")
            process.stdin.flush()
            process.wait(timeout=60)
    except Exception:
        result.update(status="error", error=traceback.format_exc())
        raise
    finally:
        if process is not None and process.poll() is None:
            process.terminate()
            try:
                process.wait(timeout=10)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        result["child_peak_rss_bytes"] = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
        result["swap_after"] = command("sysctl", "vm.swapusage")
        result["vm_after"] = command("vm_stat")
        save()
    print(result["response"], flush=True)
    print(json.dumps({k: v for k, v in result.items() if k.endswith("_s") or k.endswith("per_s")}, indent=2))
    return result


if __name__ == "__main__":
    main()
