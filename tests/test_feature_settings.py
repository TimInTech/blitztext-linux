"""Tests for the validated feature-wave settings (Qt-free)."""
from app.config import DEFAULTS
from app.feature_settings import FeatureSettings


def test_defaults_match_config_block():
    settings = FeatureSettings.from_mapping(DEFAULTS["features"])
    assert settings == FeatureSettings()
    assert set(DEFAULTS["features"]) == set(FeatureSettings.__dataclass_fields__)


def test_invalid_values_fall_back():
    settings = FeatureSettings.from_mapping({
        "prompt_modes": ["bogus", "open"],
        "collections_backend": "cloud",
        "collections_vault_subdir": "../../etc",
        "snippets_vault_file": "/etc/passwd",
        "prompt_deepen": "yes",
        "agent_profiles": [{"name": "x"}, "junk"],
    })
    assert settings.prompt_modes == ("open",)
    assert settings.collections_backend == "local"
    assert settings.collections_vault_subdir == "60_Notizen/Blitztext"
    assert settings.snippets_vault_file == "60_Notizen/CLI-Tools/Blitztext-Befehle.md"
    assert settings.prompt_deepen is False
    assert settings.agent_profiles == ({"name": "x"},)


def test_vault_backend_needs_vault_dir():
    assert FeatureSettings.from_mapping({"collections_backend": "vault"}).collections_backend == "local"
    assert FeatureSettings.from_mapping(
        {"collections_backend": "vault", "collections_vault_dir": "/srv/vault"}
    ).collections_backend == "vault"


def test_non_dict_gives_defaults():
    assert FeatureSettings.from_mapping(None) == FeatureSettings()
