import pytest

from app.config import ConfigurationError, Settings


def test_settings_use_defaults() -> None:
    settings = Settings.from_env({"APP_ENV": "development"})

    assert settings.environment == "development"
    assert settings.log_level == "INFO"
    assert settings.host == "localhost"
    assert settings.port == 8000


def test_settings_parse_all_values() -> None:
    settings = Settings.from_env(
        {
            "APP_ENV": " production ",
            "APP_LOG_LEVEL": "debug",
            "APP_HOST": "api.example.test",
            "APP_PORT": "8080",
        }
    )

    assert settings.environment == "production"
    assert settings.log_level == "DEBUG"
    assert settings.host == "api.example.test"
    assert settings.port == 8080


@pytest.mark.parametrize("value", [None, "", "   "])
def test_app_env_is_required(value: str | None) -> None:
    env = {} if value is None else {"APP_ENV": value}

    with pytest.raises(ConfigurationError, match="APP_ENV is required"):
        Settings.from_env(env)


def test_invalid_app_env_does_not_echo_value() -> None:
    value = "private-environment-value"

    with pytest.raises(ConfigurationError) as exc_info:
        Settings.from_env({"APP_ENV": value})

    assert "APP_ENV must be one of" in str(exc_info.value)
    assert value not in str(exc_info.value)


def test_invalid_log_level_does_not_echo_value() -> None:
    value = "secret-log-setting"

    with pytest.raises(ConfigurationError) as exc_info:
        Settings.from_env({"APP_ENV": "development", "APP_LOG_LEVEL": value})

    assert "APP_LOG_LEVEL must be one of" in str(exc_info.value)
    assert value not in str(exc_info.value)


@pytest.mark.parametrize("value", ["", "https://example.test", "host/path", "two words"])
def test_invalid_host_is_rejected(value: str) -> None:
    with pytest.raises(ConfigurationError, match="APP_HOST"):
        Settings.from_env({"APP_ENV": "development", "APP_HOST": value})


@pytest.mark.parametrize("value", ["not-a-number", "0", "65536", "-1"])
def test_invalid_port_is_rejected(value: str) -> None:
    with pytest.raises(ConfigurationError, match="APP_PORT"):
        Settings.from_env({"APP_ENV": "development", "APP_PORT": value})
