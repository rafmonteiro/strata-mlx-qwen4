import pytest
import yaml

from tools.connect_hermes import MODEL, URL, configure


@pytest.mark.parametrize("providers", ["[]", "\n  existing:\n    base_url: http://existing.invalid/v1\n    api_key: '${EXISTING_KEY}'"])
def test_connect_preserves_other_provider_credentials_and_config(tmp_path, providers):
    path = tmp_path / "config.yaml"
    untouched = ("# Preserve this comment and the legacy entries exactly.\n"
                 "custom_providers:\n- name: legacy\n  api_key: '${LEGACY_KEY}'\n"
                 "agent:\n  max_turns: 150\n")
    original = ("model:\n  provider: old-provider\n  default: old-model\n  stale_timeout_seconds: 900\n"
                f"providers: {providers}\n" + untouched)
    path.write_text(original)
    backup = configure(path)
    after = yaml.safe_load(path.read_text())
    assert backup.read_text() == original
    assert backup.stat().st_mode & 0o777 == 0o600
    assert path.stat().st_mode & 0o777 == 0o600
    assert untouched in path.read_text()
    assert after["model"]["default"] == MODEL
    assert after["model"]["base_url"] == URL
    assert after["model"]["stale_timeout_seconds"] == 900
    assert after["model"]["context_length"] == 65536
    assert after["providers"]["strata-mlx"]["models"][MODEL]["context_length"] == 65536
    assert after["providers"]["strata-mlx"]["extra_body"]["chat_template_kwargs"]["enable_thinking"] is False
    if providers != "[]":
        assert after["providers"]["existing"]["api_key"] == "${EXISTING_KEY}"


def test_unsupported_nonempty_provider_list_leaves_config_untouched(tmp_path):
    path = tmp_path / "config.yaml"
    original = "model:\n  default: old-model\nproviders:\n- name: ambiguous\n"
    path.write_text(original)
    with pytest.raises(ValueError, match="named-provider mapping"):
        configure(path)
    assert path.read_text() == original
    assert list(tmp_path.iterdir()) == [path]
