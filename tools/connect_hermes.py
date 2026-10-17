"""Select the local Strata endpoint in Hermes and install its per-user macOS service."""

import argparse
from datetime import datetime
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.request
import json

import yaml

ROOT = Path(__file__).resolve().parents[1]
LABEL = "io.strata-mlx.hermes"
MODEL = "qwen3.8-flash-next-q2_0"
URL = "http://127.0.0.1:8083/v1"


def configure(path):
    text = path.read_text()
    original = yaml.safe_load(text)
    model = dict(original.get("model") or {})
    model.update(provider="strata-mlx", default=MODEL, base_url=URL, api_mode="chat_completions",
                 api_key="local", context_length=65536)
    providers = original.get("providers") or {}
    if not isinstance(providers, dict):
        raise ValueError("nonempty providers must use Hermes's named-provider mapping")
    providers = {**providers, "strata-mlx": {
        "base_url": URL, "api_key": "local", "api_mode": "chat_completions", "model": MODEL,
        "context_length": 65536, "models": {MODEL: {"context_length": 65536}},
        "extra_body": {"chat_template_kwargs": {"enable_thinking": False}},
    }}
    replacements = {"model": model, "providers": providers}
    nodes = yaml.compose(text).value
    edits = []
    for i, (key, _) in enumerate(nodes):
        if key.value in replacements:
            end = nodes[i + 1][0].start_mark.index if i + 1 < len(nodes) else len(text)
            trailing = text[key.start_mark.index:end].splitlines(keepends=True)
            while trailing and (not trailing[-1].strip() or trailing[-1].lstrip().startswith("#")):
                end -= len(trailing.pop())
            edits.append((key.start_mark.index, end,
                          yaml.safe_dump({key.value: replacements.pop(key.value)}, sort_keys=False)))
    for start, end, replacement in reversed(edits):
        text = text[:start] + replacement + text[end:]
    if replacements:
        text += "\n" + yaml.safe_dump(replacements, sort_keys=False)
    updated = yaml.safe_load(text)
    assert {k: v for k, v in original.items() if k not in ("model", "providers")} == {
        k: v for k, v in updated.items() if k not in ("model", "providers")}
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    backup = path.with_name(path.name + ".pre-strata-mlx." + stamp)
    shutil.copy2(path, backup)
    backup.chmod(0o600)
    temporary = path.with_name(path.name + ".strata-mlx.tmp")
    with os.fdopen(os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w") as f:
        f.write(text)
    os.replace(temporary, path)
    print(f"Hermes config backed up: {backup}")
    return backup


def install_service():
    runtime = Path.home() / ".cache/strata-mlx/hermes"
    runtime.mkdir(parents=True, exist_ok=True)
    plist = Path.home() / "Library/LaunchAgents" / (LABEL + ".plist")
    plist.parent.mkdir(parents=True, exist_ok=True)
    data = {
        "Label": LABEL, "ProgramArguments": [sys.executable, str(ROOT / "tools/serve_http.py")],
        "WorkingDirectory": str(ROOT), "RunAtLoad": True, "KeepAlive": True,
        "ThrottleInterval": 30, "StandardOutPath": str(runtime / "http.log"),
        "StandardErrorPath": str(runtime / "http.stderr.log"),
        "EnvironmentVariables": {"PATH": "/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin", "MTL_DEBUG_LAYER": "0"},
    }
    domain = f"gui/{os.getuid()}"
    existing = subprocess.run(["launchctl", "print", domain + "/" + LABEL], capture_output=True)
    plist.write_bytes(plistlib.dumps(data))
    if existing.returncode == 0:
        subprocess.run(["launchctl", "kickstart", "-k", domain + "/" + LABEL], check=True)
    else:
        subprocess.run(["launchctl", "bootstrap", domain, str(plist)], check=True)
    deadline = time.monotonic() + 40
    health = None
    while True:
        try:
            with urllib.request.urlopen("http://127.0.0.1:8083/health", timeout=2) as response:
                health = json.load(response)
            if health.get("max_context") == 65536 and health.get("model") == MODEL:
                break
        except (urllib.error.URLError, TimeoutError):
            if time.monotonic() >= deadline:
                raise RuntimeError(f"service did not become ready; inspect {runtime / 'http.stderr.log'}")
        if time.monotonic() >= deadline:
            raise RuntimeError(f"service context/model mismatch: {health}")
        time.sleep(0.25)
    print(f"Service installed: {plist}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path.home() / ".hermes/config.yaml")
    args = parser.parse_args()
    install_service()
    configure(args.config)
    print(f"Hermes now selects {MODEL} through {URL}")


if __name__ == "__main__":
    main()
