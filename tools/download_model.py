"""Download pinned Q2_0 shards as regular files outside the disposable Hugging Face cache."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import time

REPO = "ISTA-DASLab/Qwen3.8-Flash-Next-GSQ-RCO-GGUF"
REVISION = "ed59f92082b1e93c0e96d60a8b11aab089b52f09"
SHARDS = (
    ("Qwen3.8-Flash-Next-GSQ-RCO-Q2_0-00001-of-00002.gguf", 37623740192,
     "69820c02ec7d0b45ef2ebb19d6620299db749fe2aded7f39f93c6b88b199b720"),
    ("Qwen3.8-Flash-Next-GSQ-RCO-Q2_0-00002-of-00002.gguf", 28800138432,
     "316b46f3a2dbd68c900f43136ab9449f9dcc3725dfd8c794847c204bc161e113"),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, default=Path.home() / "ai/models/Qwen3.8-Flash-Next-GSQ-RCO-GGUF")
    parser.add_argument("--shard", type=int, choices=(1, 2), help="download only this shard; otherwise both")
    args = parser.parse_args()
    args.directory = args.directory.expanduser().resolve()
    # Local-dir HTTP downloads are resumable and don't create a second shared-blob copy.
    os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
    from huggingface_hub import hf_hub_download

    args.directory.mkdir(parents=True, exist_ok=True)
    manifest_path = args.directory / "verified-shards.json"
    report = json.loads(manifest_path.read_text()) if manifest_path.exists() else {
        "repo": REPO, "revision": REVISION, "shards": {},
    }
    for number, (name, size, expected) in enumerate(SHARDS, 1):
        if args.shard and number != args.shard:
            continue
        print(f"Downloading shard {number}/2 to {args.directory / 'Q2_0' / name}", flush=True)
        path = Path(hf_hub_download(REPO, "Q2_0/" + name, revision=REVISION, local_dir=args.directory))
        if path.is_symlink() or path.stat().st_size != size:
            raise ValueError(f"expected a regular {size}-byte file: {path}")
        print(f"Verifying shard {number}/2 SHA-256", flush=True)
        with path.open("rb") as file:
            actual = hashlib.file_digest(file, "sha256").hexdigest()
        if actual != expected:
            raise ValueError(f"SHA-256 mismatch for {path}: {actual}, expected {expected}")
        report["shards"][name] = {"path": str(path.resolve()), "bytes": size, "sha256": actual,
                                  "verified_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
        manifest_path.write_text(json.dumps(report, indent=2) + "\n")
        print(f"Verified: {path}", flush=True)


if __name__ == "__main__":
    main()
