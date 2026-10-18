from tools.serve_http import MODEL_REVISION, default_model_path


def test_persistent_model_survives_legacy_cache_removal(tmp_path):
    persistent = default_model_path(tmp_path)
    assert persistent.is_relative_to(tmp_path / "ai/models")
    legacy = (tmp_path / ".cache/huggingface/hub/models--ISTA-DASLab--Qwen3.8-Flash-Next-GSQ-RCO-GGUF"
              / "snapshots" / MODEL_REVISION / "Q2_0" / persistent.name)
    legacy.parent.mkdir(parents=True)
    legacy.touch()
    assert default_model_path(tmp_path) == legacy
    persistent.parent.mkdir(parents=True)
    persistent.touch()
    assert default_model_path(tmp_path) == persistent
    legacy.unlink()
    assert default_model_path(tmp_path) == persistent
