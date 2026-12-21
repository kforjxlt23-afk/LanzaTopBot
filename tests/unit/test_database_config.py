import pytest
from sqlalchemy.engine import make_url

from app.config import ConfigurationError, DatabaseSettings


def _env(**overrides: str) -> dict[str, str]:
    values = {
        "DB_NAME": "lanzatop",
        "DB_USER": "lanzatop",
        "DB_PASSWORD": "secret-password",
    }
    values.update(overrides)
    return values


def test_database_settings_use_defaults() -> None:
    settings = DatabaseSettings.from_env(_env())

    assert settings.host == "localhost"
    assert settings.port == 5432
    assert settings.name == "lanzatop"
    assert settings.user == "lanzatop"
    assert settings.password == "secret-password"


def test_database_settings_parse_all_values() -> None:
    settings = DatabaseSettings.from_env(
        _env(
            DB_HOST=" db.internal ",
            DB_PORT="5433",
            DB_NAME="lanzatop_test",
            DB_USER="test_user",
            DB_PASSWORD=" secret with spaces ",
        )
    )

    assert settings.host == "db.internal"
    assert settings.port == 5433
    assert settings.name == "lanzatop_test"
    assert settings.user == "test_user"
    assert settings.password == " secret with spaces "


@pytest.mark.parametrize("name", ["DB_NAME", "DB_USER", "DB_PASSWORD"])
@pytest.mark.parametrize("value", [None, "", "   "])
def test_required_database_variables(name: str, value: str | None) -> None:
    env = _env()
    if value is None:
        env.pop(name)
    else:
        env[name] = value

    with pytest.raises(ConfigurationError, match=f"{name} is required"):
        DatabaseSettings.from_env(env)


def test_missing_password_does_not_echo_other_values() -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        DatabaseSettings.from_env(_env(DB_PASSWORD=""))

    assert "secret-password" not in str(exc_info.value)


@pytest.mark.parametrize("value", ["", "https://db.test", "host/path", "two words"])
def test_invalid_host_is_rejected(value: str) -> None:
    with pytest.raises(ConfigurationError, match="DB_HOST"):
        DatabaseSettings.from_env(_env(DB_HOST=value))


@pytest.mark.parametrize("value", ["not-a-number", "0", "65536", "-1"])
def test_invalid_port_is_rejected(value: str) -> None:
    with pytest.raises(ConfigurationError, match="DB_PORT"):
        DatabaseSettings.from_env(_env(DB_PORT=value))


def test_invalid_port_does_not_echo_password() -> None:
    with pytest.raises(ConfigurationError) as exc_info:
        DatabaseSettings.from_env(_env(DB_PORT="private-port-value"))

    assert "private-port-value" not in str(exc_info.value)
    assert "secret-password" not in str(exc_info.value)


def test_repr_and_str_do_not_expose_password() -> None:
    settings = DatabaseSettings.from_env(_env(DB_PASSWORD="very-secret-password"))

    assert "very-secret-password" not in repr(settings)
    assert "very-secret-password" not in str(settings)
    assert "very-secret-password" not in str(settings.url())


def test_url_points_to_postgresql_asyncpg() -> None:
    settings = DatabaseSettings.from_env(_env(DB_HOST="db", DB_PORT="5433", DB_NAME="lanzatop"))

    url = settings.url()

    assert url.drivername == "postgresql+asyncpg"
    assert url.host == "db"
    assert url.port == 5433
    assert url.database == "lanzatop"
    assert url.username == "lanzatop"
    assert url.password == "secret-password"


def test_url_escapes_special_characters_in_password() -> None:
    password = "p%ss w@rd:/?#[]"
    settings = DatabaseSettings.from_env(_env(DB_PASSWORD=password))

    rendered = settings.url().render_as_string(hide_password=False)

    assert password not in rendered
    assert make_url(rendered).password == password
    assert make_url(rendered).database == "lanzatop"
