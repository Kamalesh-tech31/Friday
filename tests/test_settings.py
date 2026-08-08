from jarvis.config.settings import get_settings


def test_settings_load():
    settings = get_settings()

    assert settings.jarvis_env == "development"