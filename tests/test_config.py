import importlib

import pytest

from pizza_bot.config import Config


def test_configuration_reads_custom_base_and_database(monkeypatch, tmp_path):
    monkeypatch.setenv("TELEGRAM_TOKEN", "fake-token")
    monkeypatch.setenv("TELEGRAM_BASE_URL", "http://127.0.0.1:9090/custom/")
    monkeypatch.setenv("DB_PATH", str(tmp_path / "orders.db"))

    config = Config.from_env()

    assert config.token == "fake-token"
    assert config.base_url.rstrip("/") == "http://127.0.0.1:9090/custom"
    assert config.db_path == str(tmp_path / "orders.db")


def test_missing_token_fails_without_import_side_effects(monkeypatch):
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    importlib.reload(importlib.import_module("pizza_bot.__main__"))

    with pytest.raises(ValueError):
        Config.from_env()


@pytest.mark.parametrize(
    "base", ["", "localhost:9090", "ftp://localhost", "http://x/?token=1"]
)
def test_invalid_base_url_is_rejected(monkeypatch, base):
    monkeypatch.setenv("TELEGRAM_TOKEN", "fake-token")
    monkeypatch.setenv("TELEGRAM_BASE_URL", base)

    with pytest.raises(ValueError):
        Config.from_env()
