from pathlib import Path
import sys

import pytest

from goalcua.config import DataClass, ModelRouter, SecurityLevel, load_framework_config


def test_router_prefers_user_priority(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    router = ModelRouter(config)
    route = router.route(capabilities=["vision"], min_trust=2, priority="latency")
    assert route.endpoint.id == "lan-vision"


def test_router_rejects_untrusted_endpoint_for_secret_data(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    router = ModelRouter(config)
    with pytest.raises(ValueError):
        router.route(capabilities=["vision"], min_trust=4, data_class=DataClass.SECRET)


def test_router_falls_back_to_lower_priority_only_when_allowed(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    router = ModelRouter(config)
    route = router.route(capabilities=["text"], min_trust=1, priority="trust")
    assert route.endpoint.id == "local-text"


def test_config_rejects_duplicate_model_ids(tmp_path):
    text = Path("examples/full-framework.toml").read_text(encoding="utf-8")
    text = text.replace('id = "lan-vision"', 'id = "local-text"')
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        load_framework_config(path)


def test_router_rejects_unknown_priority(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    with pytest.raises(ValueError):
        ModelRouter(config).route(capabilities=["text"], priority="unknown")


def test_global_security_floor_cannot_be_lowered(tmp_path):
    config = load_framework_config(Path("examples/full-framework.toml"))
    config.security_level = SecurityLevel.PARANOID
    with pytest.raises(ValueError):
        ModelRouter(config).route(capabilities=["vision"], min_security=SecurityLevel.BALANCED)


def test_config_rejects_string_booleans(tmp_path):
    text = Path("examples/full-framework.toml").read_text(encoding="utf-8")
    text = text.replace('enabled = true', 'enabled = "false"', 1)
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        load_framework_config(path)


def test_config_rejects_string_network_flags(tmp_path):
    text = Path("examples/full-framework.toml").read_text(encoding="utf-8")
    text = text.replace('follow_redirects = false', 'follow_redirects = "false"')
    text = text.replace('allow_network = false', 'allow_network = "false"')
    path = tmp_path / "config.toml"
    path.write_text(text, encoding="utf-8")
    with pytest.raises(ValueError):
        load_framework_config(path)


def test_config_rejects_url_without_host_or_with_userinfo(tmp_path):
    text = Path("examples/full-framework.toml").read_text(encoding="utf-8")
    path = tmp_path / "config.toml"
    path.write_text(text.replace("https://api.example.com/v1", "https://"), encoding="utf-8")
    with pytest.raises(ValueError):
        load_framework_config(path)
    path.write_text(text.replace("https://api.example.com/v1", "https://user:pass@api.example.com/v1"), encoding="utf-8")
    with pytest.raises(ValueError):
        load_framework_config(path)


def test_relative_paths_resolve_against_config_directory(tmp_path):
    config_path = tmp_path / "config.toml"
    config_path.write_text(Path("examples/full-framework.toml").read_text(encoding="utf-8"), encoding="utf-8")
    config = load_framework_config(config_path)
    assert Path(config.keyring.directory) == tmp_path / ".goalcua" / "keys"
    assert Path(config.anchor.path) == tmp_path / ".goalcua" / "anchor.jsonl"


@pytest.mark.skipif(sys.platform == "win32", reason="Windows symlink creation requires admin or developer mode")
def test_config_does_not_resolve_keyring_symlink(tmp_path):
    target = tmp_path / "target"
    target.mkdir()
    (tmp_path / ".goalcua").mkdir()
    (tmp_path / ".goalcua" / "keys").symlink_to(target, target_is_directory=True)
    config_path = tmp_path / "config.toml"
    config_path.write_text(Path("examples/full-framework.toml").read_text(encoding="utf-8"), encoding="utf-8")
    config = load_framework_config(config_path)
    assert Path(config.keyring.directory) == tmp_path / ".goalcua" / "keys"
