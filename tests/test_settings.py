import pytest

from tee_time import settings


def test_settings_defaults(monkeypatch):
    """Verify ensure_settings succeeds and defaults MYSQL_PORT to 3306."""
    monkeypatch.setenv("MYSQL_HOST", "127.0.0.1")
    monkeypatch.setenv("MYSQL_USER", "tee_time")
    monkeypatch.setenv("MYSQL_PASSWORD", "tee_time")
    monkeypatch.setenv("MYSQL_DATABASE", "tee_time")
    monkeypatch.delenv("MYSQL_PORT", raising=False)
    monkeypatch.setattr(settings, "load_dotenv", lambda *args, **kwargs: None)

    config = settings.ensure_settings()
    assert config["MYSQL_HOST"] == "127.0.0.1"
    assert config["MYSQL_PORT"] == "3306"
    assert config["MYSQL_USER"] == "tee_time"
    assert config["MYSQL_PASSWORD"] == "tee_time"
    assert config["MYSQL_DATABASE"] == "tee_time"


def test_settings_missing_required_env(monkeypatch):
    """Verify ensure_settings raises RuntimeError when a MySQL setting is missing."""
    for name in ("MYSQL_HOST", "MYSQL_USER", "MYSQL_PASSWORD", "MYSQL_DATABASE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(settings, "load_dotenv", lambda *args, **kwargs: None)

    with pytest.raises(RuntimeError, match="Missing required settings"):
        settings.ensure_settings()


def test_settings_reads_user_and_password_from_secret(monkeypatch):
    """With MYSQL_SECRET_ID, the user and password come from Secrets Manager."""
    monkeypatch.setenv("MYSQL_HOST", "db.example.rds.amazonaws.com")
    monkeypatch.setenv("MYSQL_DATABASE", "tee_time")
    monkeypatch.setenv("MYSQL_SECRET_ID", "arn:aws:secretsmanager:us-east-1:1:secret:db")
    monkeypatch.delenv("MYSQL_USER", raising=False)
    monkeypatch.delenv("MYSQL_PASSWORD", raising=False)
    monkeypatch.setattr(settings, "load_dotenv", lambda *args, **kwargs: None)
    monkeypatch.setattr(settings, "fetch_secret", lambda secret_id: ("admin", "s3cret"))

    config = settings.ensure_settings()
    assert config["MYSQL_HOST"] == "db.example.rds.amazonaws.com"
    assert config["MYSQL_USER"] == "admin"
    assert config["MYSQL_PASSWORD"] == "s3cret"


def test_settings_with_secret_still_requires_host(monkeypatch):
    """MYSQL_SECRET_ID replaces the user and password, not the host."""
    monkeypatch.delenv("MYSQL_HOST", raising=False)
    monkeypatch.setenv("MYSQL_DATABASE", "tee_time")
    monkeypatch.setenv("MYSQL_SECRET_ID", "db-secret")
    monkeypatch.setattr(settings, "load_dotenv", lambda *args, **kwargs: None)

    with pytest.raises(RuntimeError, match="MYSQL_HOST"):
        settings.ensure_settings()


class FakeSecretsClient:
    def __init__(self, secret_string):
        self.secret_string = secret_string

    def get_secret_value(self, SecretId):
        return {"SecretString": self.secret_string}


def test_fetch_secret_returns_username_and_password(monkeypatch):
    """fetch_secret parses the JSON that RDS-style secrets hold."""
    import boto3

    client = FakeSecretsClient('{"username": "admin", "password": "s3cret"}')
    monkeypatch.setattr(boto3, "client", lambda service: client)

    assert settings.fetch_secret("db-secret") == ("admin", "s3cret")


def test_fetch_secret_raises_runtime_error_when_a_key_is_missing(monkeypatch):
    """A secret without a password becomes a RuntimeError."""
    import boto3

    client = FakeSecretsClient('{"username": "admin"}')
    monkeypatch.setattr(boto3, "client", lambda service: client)

    with pytest.raises(RuntimeError, match="Could not read database secret"):
        settings.fetch_secret("db-secret")