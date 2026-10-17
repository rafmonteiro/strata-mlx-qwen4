"""Longer draft-enabled coding request; extract its unmodified code for independent verification."""

from pathlib import Path
import re

from e49_m4_pro_request import ROOT, main


if __name__ == "__main__":
    result = main(default_output="bench/results/e51_m4_pro_coding.json", require_mtp=True,
                  default_prompt_file=str(ROOT / "bench/tasks/e51_build_graph.md"), default_tokens=6144)
    match = re.search(r"```(?:python)?\s*\n(.*?)```", result["response"], re.S)
    if not match:
        raise ValueError("response has no complete code fence; raw answer retained")
    path = ROOT / "bench/results/e51_generated_build_graph.py"
    path.write_text(match.group(1))
    print(f"Unmodified generated code: {path}")
